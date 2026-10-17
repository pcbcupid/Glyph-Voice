"""Persistent native STT process; neither GTK nor network intake runs inference."""
import asyncio
import multiprocessing as mp
from pathlib import Path
import threading
import time


def model_files(folder):
    folder = Path(folder).expanduser().resolve(strict=True)
    files = {name: folder / f"{name}.int8.onnx" for name in ("encoder", "decoder", "joiner")}
    files["tokens"] = folder / "tokens.txt"
    if not all(path.is_file() and path.stat().st_size > 0 for path in files.values()):
        raise ValueError("Choose the extracted Unified streaming INT8 folder containing encoder, decoder, joiner and tokens.txt.")
    return {name: str(path) for name, path in files.items()}


def native_worker(pipe, files, threads):
    try:
        # Windows has no resource module. This is a Unix privacy precaution,
        # not a prerequisite for running the speech model.
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        except ImportError:
            pass
        import numpy as np
        import sherpa_onnx
        model = sherpa_onnx.OnlineRecognizer.from_transducer(
            **files, num_threads=threads, sample_rate=16000, provider="cpu",
            decoding_method="greedy_search", enable_endpoint_detection=False, debug=False)
        warm = model.create_stream()
        warm.accept_waveform(16000, np.zeros(32000, dtype=np.float32))
        warm.input_finished()
        while model.is_ready(warm):
            model.decode_stream(warm)
        del warm
        pipe.send({"ok": True})
        stream, rate, text = None, 16000, ""
        while True:
            op, value = pipe.recv()
            if op == "open":
                rate, stream = value, model.create_stream()
                text = ""
                pipe.send({"ok": True})
            elif op == "cancel":
                stream = None
                pipe.send({"ok": True})
            elif op in ("audio", "finish") and stream is not None:
                pcm = (np.frombuffer(value, dtype="<i2").astype(np.float32) / 32768
                       if op == "audio" else np.zeros(rate // 50, dtype=np.float32))
                stream.accept_waveform(rate, pcm)
                pcm.fill(0)
                if op == "finish":
                    stream.input_finished()
                decoded = False
                while model.is_ready(stream):
                    model.decode_stream(stream)
                    decoded = True
                if decoded or op == "finish":
                    text = model.get_result(stream).strip()
                if len(text.encode("utf-8")) > 48000:
                    raise ValueError("Transcript limit")
                pipe.send({"ok": True, "text": text})
                if op == "finish":
                    stream = None
            else:
                raise ValueError("Invalid stream operation")
    except (EOFError, BrokenPipeError):
        pass
    except Exception:
        try:
            pipe.send({"ok": False})
        except (OSError, EOFError):
            pass
    finally:
        pipe.close()


class Engine:
    def __init__(self):
        self.process = self.pipe = None

    def close(self):
        if self.process:
            self.process.terminate()
            self.process.join(1)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(1)
            self.process.close()
        if self.pipe:
            self.pipe.close()
        self.process = self.pipe = None

    async def load(self, folder, threads=4):
        self.close()
        ctx = mp.get_context("spawn")
        self.pipe, child = ctx.Pipe()
        self.process = ctx.Process(target=native_worker, args=(child, model_files(folder), threads), daemon=True)
        self.process.start()
        child.close()
        await self._exchange(None, None, 120)

    async def _exchange(self, op, value, timeout):
        pipe = self.pipe
        stopped = threading.Event()
        def exchange():
            if op is not None:
                pipe.send((op, value))
            until = time.monotonic() + timeout
            # Do not leave a blocking recv thread behind if native initialization
            # fails before its first response (including sandbox restrictions).
            while not stopped.is_set():
                if pipe.poll(.02):
                    return pipe.recv()
                if time.monotonic() >= until:
                    raise TimeoutError()
            raise RuntimeError("Native operation cancelled")
        try:
            result = await asyncio.wait_for(asyncio.to_thread(exchange), timeout)
            if not result.get("ok"):
                raise RuntimeError("Local recognition failed. Check the model, available RAM and transcript size.")
            return result.get("text", "")
        except TimeoutError:
            stopped.set()
            self.close()
            raise RuntimeError("Local recognition timed out. Reload the model or reduce competing CPU tasks.") from None
        except BaseException:
            stopped.set()
            self.close()
            raise

    async def command(self, op, value=None):
        return await self._exchange(op, value, 30)
