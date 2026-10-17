import asyncio
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
import wave

from aiohttp import WSMsgType, web
from aiohttp.test_utils import TestServer

from .controller import Controller
from .engine import Engine, model_files
from .polish import PolishError, basic_cleanup, parse_result, polish, request, safe_text, SYSTEM_PROMPT
from .protocol import Protocol, ProtocolError, endpoint
from . import storage


def start(sid="r1", rate=16000):
    return json.dumps({"type": "start", "version": 1, "id": sid, "sampleRate": rate,
                       "channels": 1, "encoding": "pcm_s16le", "control": "stop-v1"})


def end(count, sid="r1"):
    return json.dumps({"type": "end", "id": sid, "bytes": count})


class ProtocolTests(unittest.TestCase):
    def test_local_endpoint(self):
        self.assertEqual(endpoint("192.168.1.42"), "ws://192.168.1.42:8080/audio")
        self.assertEqual(endpoint("10.0.0.2:9000"), "ws://10.0.0.2:9000/audio")

    def test_reject_remote_or_ambiguous_addresses(self):
        for address in ("8.8.8.8", "127.0.0.1", "localhost", "192.168.01.2", "192.168.1.2:65536",
                        "http://192.168.1.2", "192.168.1.2/path", "192.168.1.2@evil.example"):
            with self.subTest(address=address), self.assertRaises(ProtocolError):
                endpoint(address)

    def test_record_and_stop(self):
        p = Protocol()
        self.assertIsNone(p.stop_command())
        self.assertEqual(p.accept(start())["rate"], 16000)
        self.assertEqual(p.stop_command(), "STOP r1")
        self.assertEqual(p.accept(bytes(1280))["pcm"], bytes(1280))
        self.assertEqual(p.accept(end(1280))["bytes"], 1280)
        self.assertIsNone(p.stop_command())

    def test_invalid_controls(self):
        for data in ("{", "[]", "null", "x" * 2049, '{"type":"unknown"}', end(0)):
            with self.subTest(data=data[:30]), self.assertRaises(ProtocolError):
                Protocol().accept(data)

    def test_invalid_format(self):
        for key, value in (("version", True), ("channels", True), ("channels", 2), ("sampleRate", 12345),
                           ("sampleRate", 16000.0), ("id", "a\nb"), ("encoding", "wav")):
            message = json.loads(start())
            message[key] = value
            with self.subTest(key=key), self.assertRaises(ProtocolError):
                Protocol().accept(json.dumps(message))

    def test_missing_start_bad_packets_and_duplicate_start(self):
        with self.assertRaises(ProtocolError):
            Protocol().accept(bytes(10))
        for data in (b"", b"x", bytes(16386), start()):
            p = Protocol()
            p.accept(start())
            with self.subTest(size=len(data)), self.assertRaises(ProtocolError):
                p.accept(data)

    def test_wrong_end_or_count(self):
        for stop in (end(2), end(0, "r2"), '{"type":"end","id":"r1","bytes":false}'):
            p = Protocol()
            p.accept(start())
            with self.assertRaises(ProtocolError):
                p.accept(stop)

    def test_no_silence_or_duration_limit(self):
        p = Protocol()
        p.accept(start())
        for _ in range(2000):
            p.accept(bytes(1280))
        self.assertIsNotNone(p.active)  # 80 seconds of silence is still recording.
        self.assertEqual(p.accept(end(2560000))["kind"], "end")


class PolishingTests(unittest.TestCase):
    def test_basic_cleanup_preserves_negation_and_technical_details(self):
        self.assertEqual(basic_cleanup("  Do not change  GPIO14 . Keep /src/API.ts and 16 kHz.\n"),
                         "Do not change GPIO14. Keep /src/API.ts and 16 kHz.")

    def test_injection_text_has_no_control_chars(self):
        self.assertEqual(basic_cleanup("hello\x1b[31m\r\nworld\x00\u202etest"), "hello[31m worldtest")

    def test_empty_and_oversized_rejected(self):
        for value in ("", "   ", "a" * 48001, None):
            with self.assertRaises(PolishError):
                safe_text(value)

    def test_ollama_is_loopback_only(self):
        url, headers, body = request({"polisher": "ollama", "llm_model": "my-model:4b"}, "Build a page")
        self.assertEqual(url, "http://127.0.0.1:11434/api/chat")
        self.assertEqual(headers, {})
        self.assertFalse(body["stream"])
        self.assertFalse(body["think"])
        self.assertIn("Do not answer", body["messages"][0]["content"])

    def test_cloud_needs_explicit_consent_and_key(self):
        config = {"polisher": "deepseek", "llm_model": "deepseek-flash", "api_key": "test-key"}
        with self.assertRaises(PolishError):
            request(config, "hello")
        config["cloud_consent"] = True
        url, headers, body = request(config, "hello")
        self.assertEqual(url, "https://api.deepseek.com/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer test-key")
        self.assertEqual(body["messages"][1]["content"], "hello")

    def test_incomplete_or_malformed_results_not_inserted(self):
        for mode, value in (("ollama", {"done": False}), ("deepseek", {"choices": []}),
                            ("deepseek", {"choices": [{"finish_reason": "length", "message": {"content": "partial"}}]})):
            with self.assertRaises(PolishError):
                parse_result(mode, value)

    def test_complete_result(self):
        self.assertEqual(parse_result("ollama", {"done": True, "done_reason": "stop", "message": {"content": "Build a page."}}), "Build a page.")


class StorageTests(unittest.TestCase):
    def test_secrets_never_saved_and_private_permissions(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(storage, "STATE", Path(folder)):
            storage.save_settings({"board": "10.0.0.2", "api_key": "do-not-save", "cloud_consent": True})
            path = Path(folder) / "settings.json"
            self.assertNotIn("do-not-save", path.read_text())
            self.assertNotIn("cloud_consent", path.read_text())
            if os.name != "nt":  # Windows protects these using the user-folder ACL.
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_history_bound_and_original_preserved(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(storage, "STATE", Path(folder)):
            for n in range(55):
                storage.save_result(str(n), "prompt")
            self.assertEqual(len(storage.history()), 50)
            self.assertEqual(storage.history()[0]["raw"], "5")
            self.assertEqual(storage.history()[-1]["raw"], "54")

    def test_model_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                model_files(folder)
            for name in ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"):
                (Path(folder) / name).write_bytes(b"fixture")
            self.assertEqual(len(model_files(folder)), 4)


class FakeEngine:
    def __init__(self, delay=0):
        self.process = True
        self.delay = delay
        self.commands = []
        self.pcm = bytearray()
        self.text = "Build a simple page."

    async def load(self, *args):
        self.process = True

    def close(self):
        self.process = None

    async def command(self, op, value=None):
        self.commands.append(op)
        if op == "open":
            await asyncio.sleep(self.delay)
        if op == "audio":
            self.pcm.extend(value)
            return self.text
        return self.text if op == "finish" else ""


class Socket:
    def __init__(self, messages):
        self.messages = iter(messages)
        self.closed = False
        self.sent = []

    async def receive(self, **kwargs):
        await asyncio.sleep(0)
        value = next(self.messages, None)
        if value is None:
            return Mock(type=WSMsgType.CLOSED)
        return Mock(type=WSMsgType.BINARY if isinstance(value, bytes) else WSMsgType.TEXT, data=value)

    async def send_str(self, value):
        self.sent.append(value)


class ControllerTests(unittest.IsolatedAsyncioTestCase):
    def make(self, engine=None, polisher=polish):
        self.events = []
        self.controller = Controller({"board": "192.168.1.42", "polisher": "cleanup"}, self.events.append,
                                     engine or FakeEngine(), polisher)
        return self.controller

    async def finish_polish(self):
        if self.controller.polishing:
            await self.controller.polishing

    async def test_start_words_kept_while_model_stream_opens(self):
        engine = FakeEngine(.1)
        c = self.make(engine)
        packets = [bytes([n, 0]) * 640 for n in range(50)]
        await c._connection(Socket([start(), *packets, end(64000)]))
        await self.finish_polish()
        self.assertEqual(engine.pcm, b"".join(packets))
        self.assertEqual([e for e in self.events if e["kind"] == "result"][0]["prompt"], engine.text)
        self.assertEqual(engine.commands[0], "open")
        self.assertEqual(engine.commands[-1], "finish")

    async def test_disconnect_mid_recording_never_generates_prompt(self):
        c = self.make()
        with self.assertRaises(ProtocolError):
            await c._connection(Socket([start(), bytes(1280)]))
        self.assertFalse(any(e["kind"] == "result" for e in self.events))

    async def test_byte_mismatch_never_generates_prompt(self):
        c = self.make()
        with self.assertRaises(ProtocolError):
            await c._connection(Socket([start(), bytes(1280), end(2000)]))
        self.assertNotIn("finish", c.engine.commands)

    async def test_remote_stop_waits_for_board_end(self):
        c = self.make()
        c.protocol.accept(start())
        c.ws = Socket([])
        await c.stop()
        self.assertEqual(c.ws.sent, ["STOP r1"])
        self.assertEqual(c.engine.commands, [])
        self.assertIsNotNone(c.protocol.active)

    async def test_polish_failure_retains_raw_no_result(self):
        async def fail(config, text):
            raise PolishError("Test provider unavailable")
        c = self.make(polisher=fail)
        await c._connection(Socket([start(), bytes(6400), end(6400)]))
        await self.finish_polish()
        errors = [e for e in self.events if e["kind"] == "error"]
        self.assertEqual(errors[0]["raw"], c.engine.text)
        self.assertFalse(any(e["kind"] == "result" for e in self.events))

    async def test_cancel_discards_late_polish(self):
        entered, release = asyncio.Event(), asyncio.Event()
        async def slow(config, text):
            entered.set()
            await release.wait()
            return "late prompt"
        c = self.make(polisher=slow)
        await c._connection(Socket([start(), bytes(6400), end(6400)]))
        await entered.wait()
        await c.cancel()
        release.set()
        await self.finish_polish()
        self.assertFalse(any(e["kind"] == "result" for e in self.events))

    async def test_new_recording_invalidates_old_polish(self):
        entered = asyncio.Event()
        async def slow(config, text):
            entered.set()
            await asyncio.sleep(5)
            return "late prompt"
        c = self.make(polisher=slow)
        await c._connection(Socket([start(), bytes(6400), end(6400)]))
        await entered.wait()
        c.polisher = polish
        await c._connection(Socket([start("r2"), bytes(6400), end(6400, "r2")]))
        await self.finish_polish()
        self.assertEqual([e["id"] for e in self.events if e["kind"] == "result"], [2])

    async def test_short_audio_or_silence_does_not_insert(self):
        for count, text in ((1280, "words"), (6400, "")):
            c = self.make()
            c.engine.text = text
            await c._connection(Socket([start(), bytes(count), end(count)]))
            self.assertTrue(any(e.get("state") == "empty" for e in self.events))
            self.assertFalse(any(e["kind"] == "result" for e in self.events))

    async def test_backlog_is_bounded_and_not_silently_trimmed(self):
        c = self.make(FakeEngine(10))
        with self.assertRaisesRegex(ProtocolError, "30 seconds"):
            await c._connection(Socket([start(), *([bytes(1280)] * 752)]))
        self.assertFalse(any(e["kind"] == "result" for e in self.events))


class IPCResponsivenessTests(unittest.IsolatedAsyncioTestCase):
    async def test_blocked_native_reply_does_not_block_intake_loop(self):
        entered, release = threading.Event(), threading.Event()
        engine = Engine()
        engine.pipe = Mock()
        def block():
            entered.set()
            release.wait(2)
            return {"ok": True, "text": "words"}
        engine.pipe.recv.side_effect = block
        task = asyncio.create_task(engine.command("audio", b"\0\0"))
        try:
            async with asyncio.timeout(1):
                while not entered.is_set():
                    await asyncio.sleep(.001)
            self.assertFalse(task.done())
            release.set()
            self.assertEqual(await task, "words")
        finally:
            release.set()
            await asyncio.gather(task, return_exceptions=True)


class NetworkTests(unittest.IsolatedAsyncioTestCase):
    async def test_ai_editor_success_and_failure_against_local_mock(self):
        state = {"mode": "success"}
        requests = []
        async def editor(req):
            requests.append(await req.json())
            if state["mode"] == "error":
                return web.Response(status=401, text="private-provider-message")
            if state["mode"] == "redirect":
                return web.Response(status=302, headers={"Location": "https://example.invalid"})
            if state["mode"] == "truncated":
                return web.json_response({"choices": [{"finish_reason": "length", "message": {"content": "partial"}}]})
            return web.json_response({"choices": [{"finish_reason": "stop", "message": {"content": "Build an accessible page. Keep the existing API unchanged."}}]})
        app = web.Application()
        app.router.add_post("/edit", editor)
        config = {"polisher": "deepseek", "llm_model": "fixture", "api_key": "fixture-key", "cloud_consent": True}
        async with TestServer(app) as server:
            original_request = request
            def local_request(config, text):
                _, headers, body = original_request(config, text)
                return str(server.make_url("/edit")), headers, body
            with patch("GLYPHWHISPER.polish.request", side_effect=local_request):
                result = await polish(config, "Make a page, don't change the API")
                self.assertEqual(result, "Build an accessible page. Keep the existing API unchanged.")
                self.assertEqual(requests[0]["messages"][0]["content"], SYSTEM_PROMPT)
                for mode in ("error", "redirect", "truncated"):
                    state["mode"] = mode
                    with self.assertRaises(PolishError) as raised:
                        await polish(config, "Make a page")
                    self.assertNotIn("private-provider-message", str(raised.exception))

    async def test_real_websocket_remote_stop_and_final_prompt(self):
        sent = bytearray()
        async def board(request):
            ws = web.WebSocketResponse()
            await ws.prepare(request)
            await ws.send_str(start())
            for _ in range(5):
                pcm = bytes(1280)
                sent.extend(pcm)
                await ws.send_bytes(pcm)
            self.assertEqual((await ws.receive()).data, "STOP r1")
            await ws.send_str(end(len(sent)))
            await asyncio.sleep(.1)
            return ws
        app = web.Application()
        app.router.add_get("/audio", board)
        async with TestServer(app) as server:
            events, complete = [], asyncio.Event()
            def emit(event):
                events.append(event)
                if event["kind"] == "partial":
                    asyncio.create_task(controller.stop())
                if event["kind"] == "result":
                    complete.set()
            engine = FakeEngine()
            controller = Controller({"board": f"127.0.0.1:{server.port}", "polisher": "cleanup"},
                                    emit, engine, allow_loopback=True)
            task = asyncio.create_task(controller.run())
            try:
                await asyncio.wait_for(complete.wait(), 3)
                self.assertEqual(engine.pcm, sent)
                self.assertEqual([e for e in events if e["kind"] == "result"][0]["prompt"], engine.text)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


TEST_MODEL = os.environ.get("GLYPHWHISPER_TEST_MODEL") or os.environ.get("VOICING_AI_TEST_MODEL")
TEST_WAV = os.environ.get("GLYPHWHISPER_TEST_WAV") or os.environ.get("VOICING_AI_TEST_WAV")


@unittest.skipUnless(TEST_MODEL, "Set GLYPHWHISPER_TEST_MODEL to run actual Parakeet")
class RealModelTests(unittest.IsolatedAsyncioTestCase):
    async def test_fixture_and_silence_through_complete_controller(self):
        engine = Engine()
        began = time.monotonic()
        await engine.load(TEST_MODEL)
        print(f"[model] load + warm-up: {time.monotonic() - began:.2f}s")
        try:
            if not TEST_WAV:
                self.fail("Set GLYPHWHISPER_TEST_WAV to a mono PCM16 speech fixture")
            fixture = Path(TEST_WAV)
            with wave.open(str(fixture)) as wav:
                self.assertEqual(wav.getsampwidth(), 2)
                self.assertEqual(wav.getnchannels(), 1)
                rate = wav.getframerate()
                pcm = wav.readframes(wav.getnframes())
            events = []
            controller = Controller({"board": "192.168.1.42", "polisher": "cleanup"}, events.append, engine)
            began = time.monotonic()
            await controller._connection(Socket([start(rate=rate), *[pcm[n:n+1280] for n in range(0, len(pcm), 1280)], end(len(pcm))]))
            await controller.polishing
            result = next(e for e in events if e["kind"] == "result")
            self.assertGreater(len(result["prompt"].split()), 4)
            print(f"[model] {len(pcm)/(rate*2):.2f}s fixture → final prompt in {time.monotonic()-began:.2f}s; {len(result['prompt'].split())} words")
            events.clear()
            silence = bytes(64000)
            await controller._connection(Socket([start("r2"), *[silence[n:n+1280] for n in range(0, len(silence), 1280)], end(len(silence), "r2")]))
            self.assertTrue(any(e.get("state") == "empty" for e in events))
            self.assertFalse(any(e["kind"] == "result" for e in events))
        finally:
            engine.close()


if __name__ == "__main__":
    unittest.main()
