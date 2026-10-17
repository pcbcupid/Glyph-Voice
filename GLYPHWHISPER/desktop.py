"""Linux keyboard permission via XDG portal. No root, screen capture or keylogger."""
import secrets

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib
from .clipboard import PortalClipboard, IFACE as CLIPBOARD_IFACE

DEST = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
IFACE = "org.freedesktop.portal.RemoteDesktop"


def paste_keys(shortcut):
    # Linux evdev codes, not X11 codes. No Enter/Return is ever generated.
    modifiers = [29, 42] if shortcut == "ctrl-shift-v" else [29]
    return [(key, 1) for key in modifiers] + [(47, 1), (47, 0)] + [(key, 0) for key in reversed(modifiers)]


class KeyboardPortal:
    def __init__(self, changed):
        self.changed = changed
        self.bus = None
        self.session = None
        self.pending = False
        self.closed_signal = None
        self.requests = {}
        self.epoch = 0
        self.clipboard = None

    @property
    def ready(self):
        return self.session is not None and not self.pending

    @property
    def insertion_ready(self):
        return self.ready and self.clipboard is not None

    def enable(self, parent=""):
        if self.pending or self.ready:
            return
        self.pending = True
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except GLib.Error:
            self.pending = False
            self.changed(False, "Desktop permission service unavailable. Copy still works.")
            return
        self.changed(False, "Approve keyboard/clipboard access in your desktop's permission dialog.")
        self._request("CreateSession", (), {"session_handle_token": GLib.Variant("s", "vta" + secrets.token_hex(8))},
                      lambda result: self._created(result, parent))

    def _request(self, method, args, options, callback):
        token = "vta" + secrets.token_hex(8)
        options = {**options, "handle_token": GLib.Variant("s", token)}
        path = f"{PATH}/request/{self.bus.get_unique_name()[1:].replace('.', '_')}/{token}"
        epoch = self.epoch

        def finish(error=None, result=None):
            pending = self.requests.pop(path, None)
            if pending is None:
                return
            self.bus.signal_unsubscribe(pending[0])
            GLib.source_remove(pending[1])
            if epoch != self.epoch:
                return
            if error:
                self.close()
                self.changed(False, error)
            else:
                callback(result)

        def response(bus, sender, object_path, interface, signal, parameters, *unused):
            code, result = parameters.unpack()
            finish("Keyboard permission was cancelled or denied. Copy still works." if code else None, result)

        signal = self.bus.signal_subscribe(DEST, "org.freedesktop.portal.Request", "Response", path,
                                          None, Gio.DBusSignalFlags.NONE, response)
        def timeout():
            self._close_path(path, "org.freedesktop.portal.Request")
            finish("Keyboard permission timed out. Try Enable insertion again.")
            return False
        timer = GLib.timeout_add_seconds(120, timeout)
        self.requests[path] = (signal, timer)
        signature = {"CreateSession": "(a{sv})", "SelectDevices": "(oa{sv})", "Start": "(osa{sv})"}[method]
        def called(bus, result, _):
            try:
                returned = bus.call_finish(result).unpack()[0]
                if returned != path:
                    finish("Desktop portal returned an unexpected request handle. Copy still works.")
            except GLib.Error:
                finish("Desktop keyboard control is unavailable. Copy still works.")
        self.bus.call(DEST, PATH, IFACE, method, GLib.Variant(signature, (*args, options)),
                      GLib.VariantType.new("(o)"), Gio.DBusCallFlags.NONE, 10000, None, called, None)

    def _created(self, result, parent):
        self.session = result.get("session_handle")
        if not self.session:
            self.close()
            self.changed(False, "Desktop portal did not create a session.")
            return
        self.closed_signal = self.bus.signal_subscribe(DEST, "org.freedesktop.portal.Session", "Closed",
            self.session, None, Gio.DBusSignalFlags.NONE, self._revoked)
        # Keyboard + write-only use of clipboard. No pointer or screen capture.
        self._request("SelectDevices", (self.session,), {"types": GLib.Variant("u", 1)},
                      lambda result: self._request_clipboard(parent))

    def _request_clipboard(self, parent):
        epoch = self.epoch
        def requested(bus, result, _):
            try:
                bus.call_finish(result)
            except GLib.Error:
                if epoch == self.epoch:
                    self.close()
                    self.changed(False, "Desktop clipboard access is unavailable. Use Copy or update the GNOME portal.")
                return
            if epoch == self.epoch:
                self._request("Start", (self.session, parent), {}, self._started)
        # This must happen BEFORE Start; a background XWayland selection is not
        # a reliable clipboard owner for native Wayland destination applications.
        self.bus.call(DEST, PATH, CLIPBOARD_IFACE, "RequestClipboard",
            GLib.Variant("(oa{sv})", (self.session, {})), None,
            Gio.DBusCallFlags.NONE, 2000, None, requested, None)

    def _started(self, result):
        self.pending = False
        if not (result.get("devices", 0) & 1):
            self.close()
            self.changed(False, "Keyboard access was not granted. Copy still works.")
        elif not result.get("clipboard_enabled", False):
            self.close()
            self.changed(False, "Clipboard access was not granted. Enable insertion again or use Copy.")
        else:
            self.clipboard = PortalClipboard(self.bus, self.session,
                lambda message: self.changed(self.insertion_ready, message))
            self.changed(True, "Insert at cursor is ready.")

    def _revoked(self, *args):
        self.close()
        self.changed(False, "Keyboard permission ended. Enable it again or use Copy.")

    def _close_path(self, path, interface):
        if self.bus:
            self.bus.call(DEST, path, interface, "Close", None, None,
                          Gio.DBusCallFlags.NONE, 2000, None, None, None)

    def close(self):
        self.epoch += 1
        if self.clipboard:
            self.clipboard.close()
            self.clipboard = None
        for path, (signal, timer) in tuple(self.requests.items()):
            self.bus.signal_unsubscribe(signal)
            GLib.source_remove(timer)
            self._close_path(path, "org.freedesktop.portal.Request")
        self.requests.clear()
        if self.closed_signal:
            self.bus.signal_unsubscribe(self.closed_signal)
            self.closed_signal = None
        if self.session:
            self._close_path(self.session, "org.freedesktop.portal.Session")
        self.session, self.pending = None, False

    def paste(self, shortcut, done, *, text=None, is_current=lambda: True):
        if not self.ready:
            done(False, "Keyboard permission is unavailable. Use Copy.")
            return
        epoch = self.epoch
        # Never send a prompt to the lock screen, nor defer it until unlock.
        def checked(bus, result, _):
            try:
                locked = bus.call_finish(result).unpack()[0]
            except GLib.Error:
                done(False, "Could not verify the desktop is unlocked. Use Copy.")
                return
            if locked or epoch != self.epoch or not is_current():
                done(False, "Desktop locked or permission ended. Prompt kept for manual copying.")
                return
            def prepared(ok, message):
                if not ok:
                    done(False, message)
                elif epoch != self.epoch or not is_current():
                    done(False, "Insertion cancelled. Prompt kept for copying.")
                else:
                    self._paste_unlocked(shortcut, done, is_current)
            if text is None:
                prepared(True, "")
            elif self.clipboard:
                self.clipboard.set_text(text, prepared)
            else:
                done(False, "Clipboard permission is unavailable. Use Copy.")
        self.bus.call("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver",
                      "GetActive", None, GLib.VariantType.new("(b)"), Gio.DBusCallFlags.NONE,
                      2000, None, checked, None)

    def _paste_unlocked(self, shortcut, done, is_current=lambda: True):
        session, epoch = self.session, self.epoch
        keys = paste_keys(shortcut)
        pressed = set()
        def release_keys():
            for held in pressed:
                self.bus.call(DEST, PATH, IFACE, "NotifyKeyboardKeycode",
                    GLib.Variant("(oa{sv}iu)", (session, {}, held, 0)), None,
                    Gio.DBusCallFlags.NONE, 1000, None, None, None)
        def send_next():
            if epoch != self.epoch or not is_current():
                release_keys()
                done(False, "Keyboard permission ended. Paste manually; do not retry automatically.")
                return
            if not keys:
                done(True, "Paste shortcut sent · review your prompt before submitting")
                return
            key, state = keys.pop(0)
            # Remember attempted presses too: a timed-out reply is ambiguous.
            if state:
                pressed.add(key)
            def sent(bus, result, _):
                try:
                    bus.call_finish(result)
                    if not state:
                        pressed.discard(key)
                    send_next()
                except GLib.Error:
                    release_keys()
                    done(False, "Paste could not be confirmed. Check the target before pasting manually.")
            self.bus.call(DEST, PATH, IFACE, "NotifyKeyboardKeycode",
                          GLib.Variant("(oa{sv}iu)", (session, {}, key, state)), None,
                          Gio.DBusCallFlags.NONE, 2000, None, sent, None)
        send_next()
