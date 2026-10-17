"""Direct Glyph connection with bounded intake, isolated STT and cancellable polish."""
import asyncio
import json
import os
import sys
import threading
import time

from aiohttp import ClientSession, ClientTimeout, WSMsgType

from .engine import Engine
from .polish import PolishError, polish
from .protocol import Protocol, ProtocolError, endpoint


class Controller:
    def __init__(self, config, emit, engine=None, polisher=polish, *, allow_loopback=False):
        self.config, self.emit = config, emit
        self.engine = engine or Engine()
        self.polisher = polisher
        self.url = endpoint(config.get("board", ""), allow_loopback=allow_loopback)
        self.ws = None
        self.protocol = Protocol()
        self.latest = 0
        self.cancelled = set()
        self.polishing = None
        self.pending_bytes = 0
        self.last_text = ""
        self.last_id = 0
        self.began = 0

    def status(self, state, message, **extra):
        self.emit({"kind": "status", "state": state, "message": message, **extra})

    async def stop(self):
        command = self.protocol.stop_command()
        if command and self.ws and not self.ws.closed:
            await self.ws.send_str(command)
            self.status("stopping", "Finishing the recording…")
        elif self.protocol.active:
            self.status("listening", "This firmware needs the BOOT button to stop recording.")

    async def cancel(self):
        self.cancelled.add(self.latest)
        if self.polishing:
            self.polishing.cancel()
        await self.stop()
        self.status("cancelled", "Cancelled. Nothing will be inserted.")

    async def _polish(self, sid, text):
        self.status("polishing", "Making your prompt…", id=sid)
        try:
            prompt = await self.polisher(self.config, text)
            if sid == self.latest and sid not in self.cancelled:
                self.emit({"kind": "result", "id": sid, "raw": text, "prompt": prompt,
                           "elapsed": round(time.monotonic() - self.began, 2),
                           "mode": self.config.get("polisher", "cleanup")})
        except PolishError as error:
            if sid == self.latest and sid not in self.cancelled:
                self.emit({"kind": "error", "id": sid, "raw": text, "message": str(error)})
        except asyncio.CancelledError:
            pass
        except Exception:
            if sid == self.latest and sid not in self.cancelled:
                self.emit({"kind": "error", "id": sid, "raw": text,
                           "message": "Prompt polishing failed. Original words are kept; nothing was inserted."})

    async def _consume(self, queue):
        current = None
        text = ""
        deferred = []
        while True:
            event = deferred.pop() if deferred else await queue.get()
            try:
                if event is None:
                    return
                kind, sid = event["kind"], event["session"]
                if kind == "start":
                    current, text = sid, ""
                    await self.engine.command("open", event["rate"])
                elif kind == "audio":
                    if current != sid:
                        raise ProtocolError("Internal audio session mismatch.")
                    pcm = bytearray(event["pcm"])
                    # Catch up already-arrived packets in one native handoff. This
                    # adds no collection delay and never crosses an end/start.
                    while len(pcm) < 8192 and not queue.empty():
                        following = queue.get_nowait()
                        if following is None or following["kind"] != "audio" or following["session"] != sid:
                            deferred.append(following)
                            break
                        pcm.extend(following["pcm"])
                        queue.task_done()
                    self.pending_bytes -= len(pcm)
                    updated = await self.engine.command("audio", bytes(pcm))
                    if updated != text:
                        text = updated
                        if sid == self.latest and sid not in self.cancelled:
                            self.last_text, self.last_id = text, sid
                            self.emit({"kind": "partial", "id": sid, "text": text})
                elif kind == "end":
                    text = await self.engine.command("finish")
                    current = None
                    if sid != self.latest or sid in self.cancelled:
                        continue
                    self.last_text, self.last_id = text, sid
                    if event["bytes"] < event["rate"] * 2 // 10 or not text.strip():
                        self.status("empty", "No speech recognized. Click BOOT to try again.")
                        continue
                    self.emit({"kind": "final", "id": sid, "text": text})
                    self.polishing = asyncio.create_task(self._polish(sid, text))
            finally:
                queue.task_done()

    async def _connection(self, ws):
        self.protocol = Protocol()
        self.pending_bytes = 0
        queue = asyncio.Queue(maxsize=4096)
        consumer = asyncio.create_task(self._consume(queue))

        async def receive():
            session, last_packet, warned = self.latest, time.monotonic(), False
            while True:
                # A quiet socket is a warning, never a successful stop or lost transcript.
                try:
                    message = await ws.receive(timeout=1)
                except asyncio.TimeoutError:
                    if self.protocol.active and time.monotonic() - last_packet > 5 and not warned:
                        warned = True
                        self.status("waiting", "Waiting for Glyph audio; recording has not ended.")
                    continue
                if message.type in (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR):
                    if self.protocol.active:
                        raise ProtocolError("Glyph disconnected during recording. Partial words are kept; nothing was inserted.")
                    await queue.put(None)
                    return
                if message.type not in (WSMsgType.TEXT, WSMsgType.BINARY):
                    continue
                event = self.protocol.accept(message.data)
                if event["kind"] == "start":
                    self.latest += 1
                    session = self.latest
                    self.cancelled.clear()
                    if self.polishing:
                        self.polishing.cancel()
                    self.last_text, self.last_id = "", session
                    self.began = last_packet = time.monotonic()
                    self.emit({"kind": "start", "id": session})
                elif event["kind"] == "audio":
                    last_packet = time.monotonic()
                    if warned:
                        warned = False
                        self.status("listening", "Listening · click BOOT again to finish")
                    self.pending_bytes += len(event["pcm"])
                    if self.pending_bytes > self.protocol.active["rate"] * 2 * 30:
                        raise ProtocolError("Recognition is over 30 seconds behind. Nothing was inserted; try fewer competing tasks.")
                else:
                    if session not in self.cancelled:
                        self.status("finalizing", "Finishing your words…", id=session)
                event["session"] = session
                try:
                    queue.put_nowait(event)
                except asyncio.QueueFull:
                    raise ProtocolError("Audio intake is full. Nothing was inserted; your partial words are kept.") from None

        reader = asyncio.create_task(receive())
        try:
            done, _ = await asyncio.wait((reader, consumer), return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
            if reader in done:
                await consumer  # Drain a valid end even if the socket closes just after it.
        finally:
            for task in (reader, consumer):
                task.cancel()
            await asyncio.gather(reader, consumer, return_exceptions=True)

    async def run(self):
        delay = 1
        try:
            while True:
                try:
                    if not getattr(self.engine, "process", None):
                        self.status("loading", "Preparing Parakeet locally…")
                        await self.engine.load(self.config["model_dir"], 4)
                    self.status("connecting", "Connecting to your Glyph…")
                    # No redirecting a private board connection to an arbitrary server.
                    async def no_redirect(session, context, params):
                        raise ProtocolError("Board redirected the audio connection; check its IP.")
                    import aiohttp
                    trace = aiohttp.TraceConfig()
                    trace.on_request_redirect.append(no_redirect)
                    async with ClientSession(timeout=ClientTimeout(total=None, connect=8), trust_env=False,
                                             trace_configs=[trace]) as client:
                        async with client.ws_connect(self.url, heartbeat=20, max_msg_size=16384, compress=0) as ws:
                            self.ws = ws
                            delay = 1
                            self.status("ready", "Ready · focus a text box, then click BOOT")
                            await self._connection(ws)
                    self.status("reconnecting", "Glyph disconnected. Reconnecting…")
                except asyncio.CancelledError:
                    raise
                except Exception as error:
                    if self.polishing:
                        self.polishing.cancel()
                    self.cancelled.add(self.latest)
                    self.emit({"kind": "error", "id": self.latest, "raw": self.last_text,
                               "message": str(error) if isinstance(error, (ProtocolError, RuntimeError, ValueError))
                               else "Connection or local recognition failed. Check Wi-Fi/model; reconnecting."})
                    self.engine.close()
                finally:
                    self.ws = None
                    self.protocol = Protocol()
                await asyncio.sleep(delay)
                delay = min(delay * 2, 15)
        finally:
            if self.polishing:
                self.polishing.cancel()
                await asyncio.gather(self.polishing, return_exceptions=True)
            self.engine.close()


async def command_lines(source):
    """Portable stdin bridge: Windows asyncio cannot connect_read_pipe to stdin.

    A bounded daemon reader does not hold up shutdown while waiting for input.
    No executor thread is left blocking asyncio.run()'s executor shutdown.
    """
    loop = asyncio.get_running_loop()
    queue = asyncio.Queue(maxsize=8)
    stopped = threading.Event()
    buffered = bytearray()

    def readline():
        if source is not sys.stdin:
            return source.readline(131073)
        # Do not leave a daemon holding Python's buffered stdin lock at exit:
        # GTK can send quit while keeping the write side of its pipe open.
        while True:
            newline = buffered.find(b"\n")
            if newline >= 0:
                if newline > 131072:
                    return ""
                line = bytes(buffered[:newline + 1])
                del buffered[:newline + 1]
                return line.decode("utf-8")
            if len(buffered) > 131072:
                return ""
            chunk = os.read(source.fileno(), 8192)
            if not chunk:
                return ""
            buffered.extend(chunk)

    def read():
        from concurrent.futures import TimeoutError as FutureTimeout
        while not stopped.is_set():
            try:
                line = readline()
            except (OSError, ValueError):
                line = ""
            if len(line) > 131072:
                line = ""  # Reject an oversized control message; never log it.
            if stopped.is_set():
                return
            put = queue.put(line)
            try:
                pending = asyncio.run_coroutine_threadsafe(put, loop)
            except RuntimeError:
                put.close()
                return
            while not stopped.is_set():
                try:
                    pending.result(timeout=.1)
                    break
                except FutureTimeout:
                    continue
                except Exception:
                    return
            if stopped.is_set():
                pending.cancel()
            if not line:
                return

    threading.Thread(target=read, name="glyph-commands", daemon=True).start()
    try:
        while line := await queue.get():
            yield line
    finally:
        stopped.set()


async def serve():
    def emit(event):
        # Private pipe to the desktop UI, never HTTP or a transcript log file.
        print(json.dumps(event, ensure_ascii=True), flush=True)
    controller = task = None
    lines = command_lines(sys.stdin)
    try:
        async for line in lines:
            try:
                command = json.loads(line)
                if not isinstance(command, dict):
                    raise ValueError("Expected command object")
                action = command.get("action")
                if action in ("connect", "disconnect", "quit"):
                    if task:
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
                        task = controller = None
                    if action == "quit":
                        return
                    if action == "connect":
                        controller = Controller(command["config"], emit)
                        task = asyncio.create_task(controller.run())
                    else:
                        emit({"kind": "status", "state": "disconnected", "message": "Disconnected"})
                elif controller and action == "stop":
                    await controller.stop()
                elif controller and action == "cancel":
                    await controller.cancel()
            except (ValueError, KeyError, TypeError):
                emit({"kind": "error", "message": "Invalid settings. Check the board IP and model folder."})
    finally:
        await lines.aclose()
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


if __name__ == "__main__":
    try:
        asyncio.run(serve())
    except KeyboardInterrupt:
        pass
