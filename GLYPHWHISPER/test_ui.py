"""UI policy checks without displaying windows, connecting a board or sending input."""
from types import SimpleNamespace, MethodType
import unittest
from unittest.mock import Mock, patch

from .ui import App


def shell():
    app = SimpleNamespace(
        generation=0, eligible=False, busy=False, connected=False, tuck_when_ready=False,
        recording_id=None, raw="", prompt="", worker=None, worker_python="unused",
        config={"auto_insert": True, "shortcut": "ctrl-v"},
        window=Mock(), hud=Mock(), status=Mock(), permission=Mock(), permission_button=Mock(),
        connect_button=Mock(), store=Mock(return_value=True), hide_later=Mock(),
        portal=SimpleNamespace(insertion_ready=True, pending=False, paste=Mock()),
        mode_changed=Mock(), enable_permission=Mock())
    app.window.get_visible.return_value = False
    app.maybe_tuck = MethodType(App.maybe_tuck, app)
    app.insert = MethodType(App.insert, app)
    return app


class UiPolicyTests(unittest.TestCase):
    def test_only_final_prompt_schedules_insertion(self):
        app = shell()
        with patch("GLYPHWHISPER.ui.GLib.idle_add") as idle:
            App.receive(app, {"kind": "start", "id": 1})
            App.receive(app, {"kind": "partial", "id": 1, "text": "Draft"})
            idle.assert_not_called()
            App.receive(app, {"kind": "final", "id": 1, "text": "Draft prompt"})
            idle.assert_not_called()
            App.receive(app, {"kind": "result", "id": 1, "raw": "Draft prompt", "prompt": "Edited prompt"})
            idle.assert_called_once_with(app.insert, app.generation, "Edited prompt")

    def test_one_attempt_with_single_line_and_rechecked_generation(self):
        app = shell()
        app.eligible = True
        app.insert(0, "Hello\nworld\x1b")
        app.insert(0, "Hello\nworld\x1b")
        app.portal.paste.assert_called_once()
        values = app.portal.paste.call_args.kwargs
        self.assertEqual(values["text"], "Hello world")
        self.assertTrue(values["is_current"]())
        app.generation += 1
        self.assertFalse(values["is_current"]())

    def test_settings_opened_and_closed_invalidates_pending_insert(self):
        app = shell()
        app.eligible = True
        app.insert(0, "A prompt")
        current = app.portal.paste.call_args.kwargs["is_current"]
        App.show_settings(app)
        app.window.get_visible.return_value = False
        self.assertFalse(current())

    def test_no_insert_when_permission_missing_or_settings_visible(self):
        for ready, visible in ((False, False), (True, True)):
            app = shell()
            app.portal.insertion_ready = ready
            app.window.get_visible.return_value = visible
            with patch("GLYPHWHISPER.ui.GLib.idle_add") as idle:
                App.receive(app, {"kind": "start", "id": 1})
                App.receive(app, {"kind": "result", "id": 1, "raw": "a", "prompt": "a"})
                idle.assert_not_called()

    def test_ready_waits_for_permission_prompt_before_hiding_settings(self):
        app = shell()
        app.tuck_when_ready = True
        app.portal.pending = True
        App.receive(app, {"kind": "status", "state": "ready", "message": "Ready"})
        app.window.hide.assert_not_called()
        app.portal.pending = False
        App.permission_changed(app, True, "Insertion enabled")
        app.window.hide.assert_called_once()
        self.assertFalse(app.tuck_when_ready)

    def test_connect_requests_permission_only_when_auto_insert_selected(self):
        for automatic in (True, False):
            with self.subTest(automatic=automatic):
                app = shell()
                app.portal.insertion_ready = False
                for name, value in (("board", "192.168.1.42"), ("model_dir", "/fake/model"),
                                    ("llm_model", ""), ("api_key", "")):
                    setattr(app, name, Mock())
                    getattr(app, name).get_text.return_value = value
                app.mode = Mock()
                app.mode.get_active_id.return_value = "cleanup"
                app.shortcut = Mock()
                app.shortcut.get_active_id.return_value = "ctrl-v"
                app.auto, app.consent = Mock(), Mock()
                app.auto.get_active.return_value = automatic
                app.consent.get_active.return_value = False
                app.receive = Mock()
                with patch("GLYPHWHISPER.engine.model_files"), patch("GLYPHWHISPER.ui.save_settings"), \
                     patch("GLYPHWHISPER.ui.Worker"):
                    App.connect_board(app)
                self.assertEqual(app.enable_permission.call_count, int(automatic))
                self.assertTrue(app.tuck_when_ready)


if __name__ == "__main__":
    unittest.main()
