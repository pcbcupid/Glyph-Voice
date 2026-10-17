"""Run with system Python, inside dbus-run-session. Never touches real input."""
import os
import unittest

from gi.repository import Gio, GLib

from .desktop import KeyboardPortal, paste_keys, DEST, PATH, IFACE
from .clipboard import IFACE as CLIPBOARD_IFACE

XML = """<node><interface name="org.freedesktop.portal.RemoteDesktop">
<method name="CreateSession"><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method>
<method name="SelectDevices"><arg type="o" direction="in"/><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method>
<method name="Start"><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="o" direction="out"/></method>
<method name="NotifyKeyboardKeycode"><arg type="o" direction="in"/><arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="in"/></method>
</interface></node>"""
SESSION_XML = """<node><interface name="org.freedesktop.portal.Session"><method name="Close"/></interface></node>"""
LOCK_XML = """<node><interface name="org.gnome.ScreenSaver"><method name="GetActive"><arg type="b" direction="out"/></method></interface></node>"""
CLIPBOARD_XML = """<node><interface name="org.freedesktop.portal.Clipboard">
<method name="RequestClipboard"><arg type="o" direction="in"/><arg type="a{sv}" direction="in"/></method>
<method name="SetSelection"><arg type="o" direction="in"/><arg type="a{sv}" direction="in"/></method>
<method name="SelectionWrite"><arg type="o" direction="in"/><arg type="u" direction="in"/><arg type="h" direction="out"/></method>
<method name="SelectionWriteDone"><arg type="o" direction="in"/><arg type="u" direction="in"/><arg type="b" direction="in"/></method>
</interface></node>"""


class PortalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        # Private test bus only. Guard against accidentally owning real desktop names.
        owner = cls.bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
            "NameHasOwner", GLib.Variant("(s)", (DEST,)), None, Gio.DBusCallFlags.NONE, 2000, None).unpack()[0]
        if owner:
            raise RuntimeError("Use dbus-run-session -- python3 -m unittest GLYPHWHISPER.test_desktop -v")
        cls.owners = []
        for name in (DEST, "org.gnome.ScreenSaver"):
            cls.bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                "RequestName", GLib.Variant("(su)", (name, 4)), None, Gio.DBusCallFlags.NONE, 2000, None)

    def setUp(self):
        self.calls, self.changes, self.objects = [], [], []
        self.denied = self.locked = self.fail_key = False
        self.clipboard_denied = self.selection_failed = False
        self.after_select = self.after_modifier = lambda: None
        self.pipe_reads = []
        self.session = PATH + "/session/test/session1"
        for path, xml, handler in ((PATH, XML, self.handle), (PATH, CLIPBOARD_XML, self.handle),
                                  (self.session, SESSION_XML, self.handle),
                                  ("/org/gnome/ScreenSaver", LOCK_XML, self.handle)):
            info = Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0]
            self.objects.append(self.bus.register_object(path, info, handler, None, None))
        self.portal = KeyboardPortal(lambda ready, message: self.changes.append((ready, message)))

    def tearDown(self):
        self.portal.close()
        self.drain()
        for obj in self.objects:
            self.bus.unregister_object(obj)
        for fd in self.pipe_reads:
            os.close(fd)

    def drain(self):
        context = GLib.MainContext.default()
        while context.pending():
            context.iteration(False)

    def until(self, predicate):
        loop = GLib.MainLoop()
        timed_out = []
        def poll():
            if predicate():
                loop.quit()
                return False
            return True
        def timeout():
            timed_out.append(True)
            loop.quit()
            return False
        poll_id = GLib.timeout_add(5, poll)
        timeout_id = GLib.timeout_add_seconds(3, timeout)
        loop.run()
        if not timed_out:
            GLib.source_remove(timeout_id)
        else:
            GLib.source_remove(poll_id)
        self.assertFalse(timed_out, "Portal callback did not complete")

    def handle(self, connection, sender, path, interface, method, parameters, invocation):
        args = parameters.unpack()
        self.calls.append((method, args))
        if method in ("CreateSession", "SelectDevices", "Start"):
            options = args[-1]
            request = PATH + "/request/" + sender[1:].replace(".", "_") + "/" + options["handle_token"]
            invocation.return_value(GLib.Variant("(o)", (request,)))
            data = {"session_handle": GLib.Variant("s", self.session)} if method == "CreateSession" else {}
            if method == "Start":
                data = {"devices": GLib.Variant("u", 1),
                        "clipboard_enabled": GLib.Variant("b", not self.clipboard_denied)}
            code = 1 if self.denied and method == "Start" else 0
            def respond():
                self.bus.emit_signal(None, request, "org.freedesktop.portal.Request", "Response", GLib.Variant("(ua{sv})", (code, data)))
                return False
            GLib.idle_add(respond)
        elif method == "GetActive":
            invocation.return_value(GLib.Variant("(b)", (self.locked,)))
        elif method == "NotifyKeyboardKeycode" and self.fail_key and args[-2:] == (47, 1):
            invocation.return_dbus_error("org.freedesktop.portal.Error.Failed", "simulated failure")
        elif method == "SetSelection":
            self.after_select()
            if self.selection_failed:
                invocation.return_dbus_error("org.freedesktop.portal.Error.Failed", "selection failed")
            else:
                invocation.return_value(None)
        elif method == "SelectionWrite":
            read, write = os.pipe()
            os.set_blocking(read, False)
            self.pipe_reads.append(read)
            descriptors = Gio.UnixFDList.new()
            index = descriptors.append(write)
            invocation.return_value_with_unix_fd_list(GLib.Variant("(h)", (index,)), descriptors)
            os.close(write)
        else:
            if method == "NotifyKeyboardKeycode" and args[-2:] == (29, 1):
                self.after_modifier()
            invocation.return_value(None)

    def enable(self):
        self.portal.enable()
        self.until(lambda: not self.portal.pending)

    def test_keyboard_only_permission_and_no_enter(self):
        self.enable()
        self.assertTrue(self.portal.ready)
        self.assertTrue(self.portal.insertion_ready)
        methods = [method for method, _ in self.calls]
        self.assertLess(methods.index("RequestClipboard"), methods.index("Start"))
        self.assertEqual(next(args[1]["types"] for method, args in self.calls if method == "SelectDevices"), 1)
        result = []
        self.portal.paste("ctrl-v", lambda *args: result.append(args))
        self.until(lambda: bool(result))
        self.assertTrue(result[0][0])
        self.assertEqual([tuple(args[-2:]) for method, args in self.calls if method == "NotifyKeyboardKeycode"], paste_keys("ctrl-v"))
        self.assertNotIn(28, [args[-2] for method, args in self.calls if method == "NotifyKeyboardKeycode"])

    def test_terminal_shortcut_has_shift_and_balanced_releases(self):
        self.assertEqual(paste_keys("ctrl-shift-v"), [(29, 1), (42, 1), (47, 1), (47, 0), (42, 0), (29, 0)])

    def test_denied_permission_never_injects(self):
        self.denied = True
        self.enable()
        self.assertFalse(self.portal.ready)
        result = []
        self.portal.paste("ctrl-v", lambda *args: result.append(args))
        self.assertFalse(result[0][0])
        self.assertFalse(any(method == "NotifyKeyboardKeycode" for method, _ in self.calls))

    def test_locked_screen_never_injects(self):
        self.enable()
        self.locked = True
        result = []
        self.portal.paste("ctrl-v", lambda *args: result.append(args))
        self.until(lambda: bool(result))
        self.assertFalse(result[0][0])
        self.assertFalse(any(method == "NotifyKeyboardKeycode" for method, _ in self.calls))

    def test_failed_paste_releases_keys_and_never_retries(self):
        self.enable()
        self.fail_key = True
        result = []
        self.portal.paste("ctrl-v", lambda *args: result.append(args))
        self.until(lambda: bool(result))
        self.until(lambda: any(method == "NotifyKeyboardKeycode" and args[-2:] == (29, 0) for method, args in self.calls))
        self.assertFalse(result[0][0])
        self.assertEqual(sum(method == "NotifyKeyboardKeycode" and args[-2:] == (47, 1) for method, args in self.calls), 1)

    def test_clipboard_denial_does_not_claim_insertion_ready(self):
        self.clipboard_denied = True
        self.enable()
        self.assertFalse(self.portal.insertion_ready)
        self.assertIn("Clipboard access", self.changes[-1][1])

    def test_clipboard_prepared_before_shortcut_and_unicode_transfer(self):
        self.enable()
        result = []
        text = "Please explain café and λ. " * 1700  # Larger than a pipe buffer.
        self.portal.paste("ctrl-v", lambda *args: result.append(args), text=text)
        self.until(lambda: bool(result))
        self.assertTrue(result[0][0])
        methods = [method for method, _ in self.calls]
        self.assertLess(methods.index("SetSelection"), methods.index("NotifyKeyboardKeycode"))
        self.bus.emit_signal(None, PATH, CLIPBOARD_IFACE, "SelectionTransfer",
            GLib.Variant("(osu)", (self.session, "text/plain;charset=utf-8", 1)))
        received = bytearray()
        def read_all():
            if self.pipe_reads:
                try:
                    received.extend(os.read(self.pipe_reads[0], 4096))
                except BlockingIOError:
                    pass
            return len(received) == len(text.encode()) and any(
                method == "SelectionWriteDone" for method, _ in self.calls)
        self.until(read_all)
        self.assertEqual(received.decode(), text)
        self.assertIn(("SelectionWriteDone", (self.session, 1, True)), self.calls)
        self.assertFalse(any(method == "SelectionRead" for method, _ in self.calls))

    def test_selection_failure_never_sends_paste(self):
        self.enable()
        self.selection_failed = True
        result = []
        self.portal.paste("ctrl-v", lambda *args: result.append(args), text="Do not submit.")
        self.until(lambda: bool(result))
        self.assertFalse(result[0][0])
        self.assertFalse(any(method == "NotifyKeyboardKeycode" for method, _ in self.calls))

    def test_cancel_during_clipboard_setup_never_sends_paste(self):
        self.enable()
        current = [True]
        self.after_select = lambda: current.__setitem__(0, False)
        result = []
        self.portal.paste("ctrl-v", lambda *args: result.append(args), text="Old prompt",
                          is_current=lambda: current[0])
        self.until(lambda: bool(result))
        self.assertFalse(result[0][0])
        self.assertFalse(any(method == "NotifyKeyboardKeycode" for method, _ in self.calls))

    def test_cancel_after_modifier_releases_without_pasting(self):
        self.enable()
        current = [True]
        self.after_modifier = lambda: current.__setitem__(0, False)
        result = []
        self.portal.paste("ctrl-v", lambda *args: result.append(args), text="Old prompt",
                          is_current=lambda: current[0])
        self.until(lambda: bool(result))
        self.until(lambda: ("NotifyKeyboardKeycode", (self.session, {}, 29, 0)) in self.calls)
        self.assertFalse(result[0][0])
        self.assertFalse(any(method == "NotifyKeyboardKeycode" and args[-2] == 47 for method, args in self.calls))

    def test_locked_screen_does_not_replace_clipboard(self):
        self.enable()
        self.locked = True
        result = []
        self.portal.paste("ctrl-v", lambda *args: result.append(args), text="Do not insert")
        self.until(lambda: bool(result))
        self.assertFalse(result[0][0])
        self.assertFalse(any(method == "SetSelection" for method, _ in self.calls))


if __name__ == "__main__":
    unittest.main()
