"""Offscreen Qt policy tests; native input and storage are replaced with fakes."""
import os
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import sys
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from .qt_ui import App, Worker


class QtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication(["test-glyph"])
        cls.qt.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.app = App(sys.executable, smoke="unused")
        self.app.config = {"auto_insert": True, "shortcut": "ctrl-v"}
        self.app.input = Mock()
        self.app.input.target.return_value = 42
        self.app.store = Mock(return_value=True)
        self.app.hide()

    def tearDown(self):
        self.app.shutdown()
        self.app.deleteLater()
        self.qt.processEvents()

    def drain(self, seconds=.15):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.qt.processEvents()
            time.sleep(.005)

    def start(self, sid=1):
        self.app.receive({"kind": "start", "id": sid})

    def result(self, sid=1):
        self.app.receive({"kind": "result", "id": sid, "raw": "a prompt", "prompt": "A prompt.\nSecond line."})

    def test_overlay_cannot_take_focus_and_settings_start_collapsed(self):
        self.assertTrue(self.app.hud.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        self.assertTrue(self.app.hud.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating))
        self.assertFalse(self.app.settings.isVisible())

    def test_cli_preview_exits_without_worker_or_permissions(self):
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / "preview.png"
            result = subprocess.run([sys.executable, "-m", "GLYPHWHISPER.qt_ui", "--worker-python", sys.executable,
                                     "--smoke-test", str(image)], capture_output=True, text=True, timeout=15,
                                    cwd=Path(__file__).resolve().parents[1])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(image.is_file())
            self.assertIn('"overlay_no_focus": true', result.stdout)

    def test_only_final_result_inserts_once_and_single_line(self):
        self.start()
        self.app.receive({"kind": "partial", "id": 1, "text": "draft"})
        self.app.receive({"kind": "final", "id": 1, "text": "draft prompt"})
        self.drain()
        self.app.input.paste.assert_not_called()
        self.result()
        self.drain()
        self.app.input.paste.assert_called_once_with("ctrl-v", 42)
        self.assertEqual(QApplication.clipboard().text(), "A prompt. Second line.")
        self.app.insert(self.app.generation, "duplicate")
        self.app.input.paste.assert_called_once()

    def test_settings_invalidates_clipboard_to_shortcut_race(self):
        self.start()
        generation = self.app.generation
        self.app.busy = False
        self.app.insert(generation, "do not paste")
        self.app.show_settings()
        self.app.hide()
        self.drain()
        self.app.input.paste.assert_not_called()

    def test_new_session_ignores_stale_result_and_partial(self):
        self.start(1)
        self.start(2)
        self.result(1)
        self.app.receive({"kind": "partial", "id": 1, "text": "stale"})
        self.drain()
        self.assertEqual(self.app.raw, "")
        self.app.input.paste.assert_not_called()

    def test_lock_or_focus_change_never_retries_after_unlock(self):
        self.start()
        self.app.input.target.return_value = None
        self.app.check_target()
        self.app.input.target.return_value = 42
        self.result()
        self.drain()
        self.app.input.paste.assert_not_called()

    def test_interrupted_recording_keeps_words_without_inserting(self):
        self.start()
        self.app.receive({"kind": "error", "id": 1, "raw": "keep these words", "message": "Disconnected"})
        self.drain()
        self.assertEqual(self.app.raw, "keep these words")
        self.app.store.assert_called_once_with("keep these words", "", "interrupted")
        self.app.input.paste.assert_not_called()

    def test_copy_only_setting(self):
        self.app.config["auto_insert"] = False
        self.start()
        self.result()
        self.drain()
        self.app.input.paste.assert_not_called()

    def test_qprocess_worker_starts_and_quits_with_real_stdio(self):
        events = []
        worker = Worker(sys.executable, events.append, self.app)
        try:
            worker.send("disconnect")
            end = time.monotonic() + 10
            while not events and time.monotonic() < end:
                self.drain(.05)
            self.assertTrue(any(e.get("state") == "disconnected" for e in events), events)
        finally:
            worker.close_worker()


if __name__ == "__main__":
    unittest.main()
