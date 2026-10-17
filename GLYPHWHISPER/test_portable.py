"""Cross-platform regression checks. No real keyboard, clipboard, cloud or board."""
import asyncio
import ctypes
import io
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from . import launcher
from .controller import command_lines
from .native_input import InputUnavailable, MacInput, WindowsInput, X11Input, create_input, key_sequence


class LauncherTests(unittest.TestCase):
    def test_windows_paths_use_scripts(self):
        with patch.object(sys, "platform", "win32"), patch.dict(os.environ, {}, clear=True):
            candidates = launcher.python_candidates()
        self.assertTrue(any(p.parts[-3:] == (".venv", "Scripts", "python.exe") for p in candidates))

    def test_windows_auto_never_imports_gtk(self):
        with patch.object(sys, "platform", "win32"), patch.object(launcher, "supports", return_value=True) as supports:
            self.assertEqual(launcher.select_ui("auto")[0], "qt")
            self.assertFalse(any("import gi" in call.args[1] for call in supports.call_args_list))

    def test_gnome_keeps_known_portal_frontend(self):
        with patch.object(sys, "platform", "linux"), patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}), patch.object(launcher, "supports", return_value=True):
            self.assertEqual(launcher.select_ui("auto"), ("gtk", "/usr/bin/python3"))
            self.assertEqual(launcher.select_ui("qt")[0], "qt")

    def test_platform_selection(self):
        for platform, name in (("win32", "WindowsInput"), ("darwin", "MacInput"), ("linux", "X11Input")):
            with patch.object(sys, "platform", platform), patch("GLYPHWHISPER.native_input." + name) as constructor:
                self.assertIs(create_input(), constructor.return_value)

    def test_desktop_install_skips_node_and_web_build(self):
        from installation import setup
        with patch.object(sys, "argv", ["setup", "--glyph-whisper", "--skip-model"]), \
             patch("GLYPHWHISPER.setup.install") as install, patch.object(setup, "install_node") as node, \
             patch.object(setup.launcher, "build_web") as web:
            setup.main()
        install.assert_called_once_with(skip_model=True, models_dir=None)
        node.assert_not_called()
        web.assert_not_called()


class StdinTests(unittest.IsolatedAsyncioTestCase):
    async def test_bounded_reader_and_eof(self):
        lines = [line async for line in command_lines(io.StringIO('first\nsecond\n'))]
        self.assertEqual(lines, ['first\n', 'second\n'])

    async def test_oversize_is_rejected(self):
        self.assertEqual([line async for line in command_lines(io.StringIO('x' * 131073))], [])


class WorkerLifecycleTests(unittest.TestCase):
    def test_quit_exits_even_when_gui_keeps_stdin_open(self):
        process = subprocess.Popen([sys.executable, "-m", "GLYPHWHISPER.controller"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            cwd=Path(__file__).resolve().parents[1])
        try:
            process.stdin.write('{"action":"quit"}\n')
            process.stdin.flush()
            self.assertEqual(process.wait(timeout=8), 0, process.stderr.read())
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=3)
            for pipe in (process.stdin, process.stdout, process.stderr):
                pipe.close()

    def test_real_stdio_quit_and_malformed_commands(self):
        result = subprocess.run([sys.executable, "-m", "GLYPHWHISPER.controller"],
            input='[]\n{"action":"disconnect"}\n{"action":"quit"}\n', text=True,
            capture_output=True, timeout=15, cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Invalid settings", result.stdout)
        self.assertIn('"state": "disconnected"', result.stdout)


class NativeInputTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform in ("win32", "darwin"), "Native API imports need the matching OS")
    def test_os_adapter_imports_without_requesting_permission_or_input(self):
        backend = WindowsInput() if sys.platform == "win32" else MacInput()
        if sys.platform == "darwin":
            self.assertTrue(callable(backend.ax.AXIsProcessTrustedWithOptions))
            self.assertTrue(callable(backend.q.CGEventCreateKeyboardEvent))
        else:
            self.assertTrue(callable(backend.kernel.WTSGetActiveConsoleSessionId))

    def test_balanced_shortcut_and_no_enter(self):
        self.assertEqual(key_sequence([17, 16], 86), [(17, True), (16, True), (86, True), (86, False), (16, False), (17, False)])
        self.assertNotIn(13, [code for code, _ in key_sequence([17], 86)])

    def windows(self):
        api = Mock()
        with patch.object(ctypes, "WinDLL", return_value=api, create=True):
            backend = WindowsInput()
        backend.target = Mock(return_value=42)
        api.GetAsyncKeyState.return_value = 0
        return backend, api

    def test_windows_structure_layout_and_shortcut(self):
        backend, api = self.windows()
        self.assertEqual(ctypes.sizeof(backend.Input), 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)
        api.SendInput.return_value = 6
        backend.paste("ctrl-shift-v", 42)
        events = api.SendInput.call_args.args[1]
        self.assertEqual([(e.payload.keyboard.vk, e.payload.keyboard.flags) for e in events],
                         [(17, 0), (16, 0), (86, 0), (86, 2), (16, 2), (17, 2)])

    def test_windows_failed_paste_releases_without_retry(self):
        backend, api = self.windows()
        api.SendInput.return_value = 1
        with self.assertRaises(InputUnavailable):
            backend.paste("ctrl-v", 42)
        self.assertEqual(api.SendInput.call_count, 2)
        self.assertTrue(all(e.payload.keyboard.flags == 2 for e in api.SendInput.call_args.args[1]))

    def test_windows_changed_focus_or_modifier_never_pastes(self):
        backend, api = self.windows()
        with self.assertRaises(InputUnavailable):
            backend.paste("ctrl-v", 99)
        api.GetAsyncKeyState.return_value = 0x8000
        with self.assertRaises(InputUnavailable):
            backend.paste("ctrl-v", 42)
        api.SendInput.assert_not_called()

    def test_windows_disconnected_or_secure_desktop_refuses_target(self):
        backend, api = self.windows()
        del backend.target
        backend.kernel.WTSGetActiveConsoleSessionId.return_value = 0xFFFFFFFF
        self.assertIsNone(backend.target())
        api.OpenInputDesktop.assert_not_called()
        backend.kernel.WTSGetActiveConsoleSessionId.return_value = 0
        api.OpenInputDesktop.return_value = None
        self.assertIsNone(backend.target())
        api.SendInput.assert_not_called()

    def mac(self):
        backend = MacInput.__new__(MacInput)
        backend.q = Mock(kCGEventSourceStateCombinedSessionState=0, kCGEventFlagMaskCommand=1,
                         kCGEventFlagMaskControl=2, kCGEventFlagMaskAlternate=4, kCGEventFlagMaskShift=8,
                         kCGHIDEventTap=0, kCGSessionOnConsoleKey="console")
        backend.q.CGEventSourceFlagsState.return_value = 0
        backend.target = Mock(return_value=42)
        return backend

    def test_mac_uses_command_v_without_enter(self):
        backend = self.mac()
        backend.paste("ctrl-v", 42)  # Old saved Linux config cannot send Ctrl on Mac.
        self.assertEqual([c.args[1:] for c in backend.q.CGEventCreateKeyboardEvent.call_args_list],
                         [(55, True), (9, True), (9, False), (55, False)])
        self.assertEqual(backend.q.CGEventPost.call_count, 4)
        self.assertEqual([c.args[1] for c in backend.q.CGEventSetFlags.call_args_list], [1, 1, 1, 0])

    def test_mac_permission_lock_and_self_checks(self):
        backend = self.mac()
        del backend.target
        backend.ax = Mock()
        backend.apps = Mock()
        backend.ax.AXIsProcessTrusted.return_value = False
        self.assertIsNone(backend.target())
        backend.ax.AXIsProcessTrusted.return_value = True
        backend.q.CGSessionCopyCurrentDictionary.return_value = {"console": True, "CGSSessionScreenIsLocked": True}
        self.assertIsNone(backend.target())
        backend.q.CGSessionCopyCurrentDictionary.return_value = {"console": True}
        app = backend.apps.NSWorkspace.sharedWorkspace.return_value.frontmostApplication.return_value
        app.bundleIdentifier.return_value = "test.app"
        app.processIdentifier.return_value = os.getpid()
        self.assertIsNone(backend.target())

    def test_wayland_never_uses_x11_input(self):
        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}):
            with self.assertRaisesRegex(InputUnavailable, "Wayland"):
                X11Input()


if __name__ == "__main__":
    unittest.main()
