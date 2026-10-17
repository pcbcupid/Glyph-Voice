"""Opt-in local fixture benchmark. No microphone, text insertion or cloud requests."""
import argparse
import asyncio
import time
import wave

from .engine import Engine


async def benchmark(args):
    with wave.open(args.wav) as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise ValueError("Use mono PCM16 WAV")
        rate = wav.getframerate()
        pcm = wav.readframes(wav.getnframes())
    for threads in args.threads:
        engine = Engine()
        try:
            began = time.monotonic()
            await engine.load(args.model, threads)
            loaded = time.monotonic() - began
            await engine.command("open", rate)
            began = time.monotonic()
            for offset in range(0, len(pcm), 1280):
                await engine.command("audio", pcm[offset:offset+1280])
            text = await engine.command("finish")
            elapsed = time.monotonic() - began
            duration = len(pcm) / rate / 2
            print(f"threads={threads} warmup={loaded:.2f}s audio={duration:.2f}s decode={elapsed:.2f}s "
                  f"real_time_factor={elapsed/duration:.2f} words={len(text.split())}", flush=True)
        finally:
            engine.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--wav", required=True)
    parser.add_argument("--threads", nargs="+", type=int, default=[1, 2, 4])
    args = parser.parse_args()
    if any(n < 1 or n > 8 for n in args.threads):
        parser.error("Choose 1–8 threads")
    asyncio.run(benchmark(args))
