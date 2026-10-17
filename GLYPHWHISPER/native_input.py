"""Small OS adapters. Never focus another application, read text, or press Enter.

All OS imports are lazy: the shared speech worker has no GUI dependencies.
Clipboard ownership belongs to Qt; these adapters only check the desktop and
send a paste shortcut. Unsupported/locked desktops fail closed to manual Copy.
"""
import os
import sys


class InputUnavailable(RuntimeError):
    pass


def key_sequence(modifiers, key):
    return [(code, True) for code in modifiers] + [(key, True), (key, False)] + [
        (code, False) for code in reversed(modifiers)]


class WindowsInput:
    def __init__(self):
        import ctypes as c
        self.c = c
        self.api = c.WinDLL("user32", use_last_error=True)
        self.kernel = c.WinDLL("kernel32", use_last_error=True)
        self.kernel.WTSGetActiveConsoleSessionId.argtypes = []
        self.kernel.WTSGetActiveConsoleSessionId.restype = c.c_uint32
        self.kernel.ProcessIdToSessionId.argtypes = [c.c_uint32, c.POINTER(c.c_uint32)]
        self.kernel.ProcessIdToSessionId.restype = c.c_int
        # Explicit pointer-sized declarations are essential on 64-bit Windows.
        signatures = {
            "GetForegroundWindow": ([], c.c_void_p),
            "OpenInputDesktop": ([c.c_uint32, c.c_int, c.c_uint32], c.c_void_p),
            "CloseDesktop": ([c.c_void_p], c.c_int),
            "GetUserObjectInformationW": ([c.c_void_p, c.c_int, c.c_void_p, c.c_uint32, c.POINTER(c.c_uint32)], c.c_int),
            "GetAsyncKeyState": ([c.c_int], c.c_short),
            "GetWindowThreadProcessId": ([c.c_void_p, c.POINTER(c.c_uint32)], c.c_uint32),
            "SendInput": ([c.c_uint32, c.c_void_p, c.c_int], c.c_uint32),
        }
        for name, (args, result) in signatures.items():
            fn = getattr(self.api, name)
            fn.argtypes, fn.restype = args, result

        class Keyboard(c.Structure):
            _fields_ = [("vk", c.c_uint16), ("scan", c.c_uint16), ("flags", c.c_uint32),
                        ("time", c.c_uint32), ("extra", c.c_size_t)]
        class Mouse(c.Structure):
            _fields_ = [("x", c.c_int32), ("y", c.c_int32), ("data", c.c_uint32),
                        ("flags", c.c_uint32), ("time", c.c_uint32), ("extra", c.c_size_t)]
        class Payload(c.Union):
            _fields_ = [("keyboard", Keyboard), ("mouse", Mouse)]
        class Input(c.Structure):
            _fields_ = [("type", c.c_uint32), ("payload", Payload)]
        self.Input, self.Keyboard = Input, Keyboard

    def enable(self):
        return "Insertion available for normal Windows apps; elevated/secure windows may reject it."

    def target(self):
        c = self.c
        session = c.c_uint32()
        if not self.kernel.ProcessIdToSessionId(os.getpid(), c.byref(session)):
            return None
        if session.value != self.kernel.WTSGetActiveConsoleSessionId():
            return None  # Disconnected/RDP sessions are Copy-only, not queued input.
        desktop = self.api.OpenInputDesktop(0, False, 1)  # DESKTOP_READOBJECTS
        if not desktop:
            return None
        try:
            name, needed = c.create_unicode_buffer(256), c.c_uint32()
            if not self.api.GetUserObjectInformationW(desktop, 2, name, c.sizeof(name), c.byref(needed)):
                return None
            if name.value.casefold() != "default":
                return None  # Lock/UAC/secure desktop: never paste or defer.
            window = self.api.GetForegroundWindow()
            pid = c.c_uint32()
            self.api.GetWindowThreadProcessId(window, c.byref(pid))
            return window if window and pid.value and pid.value != os.getpid() else None
        finally:
            self.api.CloseDesktop(desktop)

    def paste(self, shortcut, target):
        if not target or self.target() != target:
            raise InputUnavailable("Desktop locked or focus changed. Use Copy.")
        if any(self.api.GetAsyncKeyState(key) & 0x8000 for key in (0x10, 0x11, 0x12, 0x5B, 0x5C)):
            raise InputUnavailable("Release modifier keys, then paste manually. No automatic retry.")
        sequence = key_sequence([0x11, 0x10] if shortcut == "ctrl-shift-v" else [0x11], 0x56)
        events = (self.Input * len(sequence))()
        for event, (key, down) in zip(events, sequence):
            event.type = 1
            event.payload.keyboard = self.Keyboard(key, 0, 0 if down else 2, 0, 0)
        count = self.api.SendInput(len(events), events, self.c.sizeof(self.Input))
        if count != len(events):
            # Release attempted keys only, never retry a possibly delivered paste.
            releases = (self.Input * 3)()
            for event, key in zip(releases, (0x56, 0x10, 0x11)):
                event.type = 1
                event.payload.keyboard = self.Keyboard(key, 0, 2, 0, 0)
            self.api.SendInput(3, releases, self.c.sizeof(self.Input))
            raise InputUnavailable("Windows blocked or interrupted paste. Check the target and use Copy; do not run as administrator.")


class MacInput:
    def __init__(self):
        import Quartz
        import AppKit
        import ApplicationServices
        self.q, self.apps, self.ax = Quartz, AppKit, ApplicationServices

    def enable(self):
        self.ax.AXIsProcessTrustedWithOptions({self.ax.kAXTrustedCheckOptionPrompt: True})
        return "Allow this Python/terminal in System Settings → Privacy & Security → Accessibility. Then reconnect."

    def target(self):
        if not self.ax.AXIsProcessTrusted():
            return None
        session = self.q.CGSessionCopyCurrentDictionary()
        if not session or not session.get(self.q.kCGSessionOnConsoleKey, False):
            return None
        if session.get("CGSSessionScreenIsLocked", False):
            return None
        app = self.apps.NSWorkspace.sharedWorkspace().frontmostApplication()
        if not app or app.bundleIdentifier() in ("com.apple.loginwindow", "com.apple.ScreenSaver.Engine"):
            return None
        pid = app.processIdentifier()
        return pid if pid != os.getpid() else None

    def paste(self, shortcut, target):
        q = self.q
        if not target or self.target() != target:
            raise InputUnavailable("Accessibility permission missing, desktop locked, or focus changed. Use Copy.")
        flags = q.CGEventSourceFlagsState(q.kCGEventSourceStateCombinedSessionState)
        mask = q.kCGEventFlagMaskCommand | q.kCGEventFlagMaskControl | q.kCGEventFlagMaskAlternate | q.kCGEventFlagMaskShift
        if flags & mask:
            raise InputUnavailable("Release modifier keys and paste manually. No automatic retry.")
        # macOS uses Cmd+V (also in Terminal), never Windows/Linux Ctrl+V.
        sequence = key_sequence([55], 9)  # kVK_Command, kVK_ANSI_V
        events = [q.CGEventCreateKeyboardEvent(None, key, down) for key, down in sequence]
        if any(event is None for event in events):
            raise InputUnavailable("macOS could not prepare paste. Use Copy.")
        pressed = set()
        try:
            for event, (key, down) in zip(events, sequence):
                if down:
                    pressed.add(key)
                q.CGEventSetFlags(event, 0 if key == 55 and not down else q.kCGEventFlagMaskCommand)
                q.CGEventPost(q.kCGHIDEventTap, event)
                if not down:
                    pressed.discard(key)
        finally:
            # If posting fails after a key-down, release it without another paste.
            for key in pressed:
                release = q.CGEventCreateKeyboardEvent(None, key, False)
                if release is not None:
                    q.CGEventSetFlags(release, 0)
                    q.CGEventPost(q.kCGHIDEventTap, release)


class X11Input:
    def __init__(self):
        if os.environ.get("XDG_SESSION_TYPE") == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
            raise InputUnavailable("Wayland: use --ui gtk with the keyboard/clipboard portal, or use Copy here.")
        from Xlib import display, X, XK
        from Xlib.ext import xtest
        self.d, self.X, self.XK, self.xtest = display.Display(), X, XK, xtest
        if not self.d.has_extension("XTEST"):
            raise InputUnavailable("X11 XTEST is unavailable. Use Copy.")

    def enable(self):
        return "X11 insertion enabled. Keep your destination focused; no root permission is needed."

    def unlocked(self):
        from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage
        # Try known implementations; an unknown lock state is NOT permission.
        for service, path, interface in (
            ("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver"),
            ("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver"),
            ("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver"),
            ("org.cinnamon.ScreenSaver", "/org/cinnamon/ScreenSaver", "org.cinnamon.ScreenSaver"),
            ("org.xfce.ScreenSaver", "/org/xfce/ScreenSaver", "org.xfce.ScreenSaver"),
        ):
            remote = QDBusInterface(service, path, interface, QDBusConnection.sessionBus())
            remote.setTimeout(150)
            if remote.isValid():
                reply = remote.call("GetActive")
                if reply.type() == QDBusMessage.MessageType.ReplyMessage and reply.arguments():
                    return reply.arguments()[0] is False
        return False

    def target(self):
        if not self.unlocked():
            return None
        focus = self.d.get_input_focus().focus
        return getattr(focus, "id", None)

    def paste(self, shortcut, target):
        if not target or self.target() != target:
            raise InputUnavailable("Desktop lock state unknown/locked, or focus changed. Use Copy.")
        def code(name):
            return self.d.keysym_to_keycode(self.XK.string_to_keysym(name))
        held = self.d.query_keymap()
        for name in ("Control_L", "Control_R", "Shift_L", "Shift_R", "Alt_L", "Alt_R", "Super_L", "Super_R"):
            key = code(name)
            if key and held[key // 8] & (1 << (key % 8)):
                raise InputUnavailable("Release modifier keys and paste manually. No automatic retry.")
        modifiers = [code("Control_L")]
        if shortcut == "ctrl-shift-v":
            modifiers.append(code("Shift_L"))
        sequence = key_sequence(modifiers, code("v"))
        if any(not key for key, _ in sequence):
            raise InputUnavailable("Keyboard layout has no paste key. Use Copy.")
        pressed = set()
        try:
            for key, down in sequence:
                if down:
                    pressed.add(key)
                self.xtest.fake_input(self.d, self.X.KeyPress if down else self.X.KeyRelease, key)
                if not down:
                    pressed.discard(key)
            self.d.sync()
        finally:
            for key in pressed:
                self.xtest.fake_input(self.d, self.X.KeyRelease, key)
            self.d.flush()


def create_input():
    if sys.platform == "win32":
        return WindowsInput()
    if sys.platform == "darwin":
        return MacInput()
    if sys.platform.startswith("linux"):
        return X11Input()
    raise InputUnavailable("Automatic insertion is unavailable on this OS. Copy still works.")
