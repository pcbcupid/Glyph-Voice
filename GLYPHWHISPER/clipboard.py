"""Write-only clipboard for a permissioned portal session, including Wayland targets."""
from gi.repository import Gio, GLib

DEST = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
IFACE = "org.freedesktop.portal.Clipboard"
MIME_TYPES = ("text/plain;charset=utf-8", "text/plain")


class PortalClipboard:
    def __init__(self, bus, session, failed):
        self.bus, self.session, self.failed = bus, session, failed
        self.text = b""
        self.closed = False
        self.transfers = {}
        self.signal = bus.signal_subscribe(DEST, IFACE, "SelectionTransfer", PATH,
            None, Gio.DBusSignalFlags.NONE, self._transfer)

    def set_text(self, text, done):
        if self.closed:
            done(False, "Clipboard permission ended. Use Copy.")
            return
        self.text = text.encode("utf-8")
        def selected(bus, result, _):
            try:
                bus.call_finish(result)
                done(not self.closed, "Clipboard permission ended. Use Copy." if self.closed else "")
            except GLib.Error:
                done(False, "Could not prepare the desktop clipboard. Use Copy.")
        self.bus.call(DEST, PATH, IFACE, "SetSelection",
            GLib.Variant("(oa{sv})", (self.session, {"mime_types": GLib.Variant("as", MIME_TYPES)})),
            None, Gio.DBusCallFlags.NONE, 2000, None, selected, None)

    def _done(self, serial, success):
        if not self.closed:
            self.bus.call(DEST, PATH, IFACE, "SelectionWriteDone",
                GLib.Variant("(oub)", (self.session, serial, success)), None,
                Gio.DBusCallFlags.NONE, 2000, None, None, None)
            if not success:
                self.failed("Clipboard transfer failed. Your prompt is kept; use Copy.")

    def _transfer(self, bus, sender, path, interface, signal, parameters):
        session, mime, serial = parameters.unpack()
        if self.closed or session != self.session:
            return
        if mime not in MIME_TYPES or not self.text or len(self.transfers) >= 8:
            self._done(serial, False)
            return
        # Snapshot this request. A later prompt must not change a transfer in progress.
        data = self.text
        cancel = Gio.Cancellable()
        def timeout():
            cancel.cancel()
            return False
        timer = GLib.timeout_add_seconds(5, timeout)
        self.transfers[serial] = (cancel, timer)

        def complete(success):
            pending = self.transfers.pop(serial, None)
            if pending and not pending[0].is_cancelled():
                GLib.source_remove(pending[1])
            self._done(serial, success)

        def opened(connection, result, _):
            try:
                reply, descriptors = connection.call_with_unix_fd_list_finish(result)
                fd = descriptors.get(reply.unpack()[0])
            except (GLib.Error, AttributeError):
                complete(False)
                return
            stream = Gio.UnixOutputStream.new(fd, True)
            def written(output, result, _):
                try:
                    ok, size = output.write_all_finish(result)
                    success = ok and size == len(data)
                except GLib.Error:
                    success = False
                finally:
                    try:
                        output.close(None)
                    except GLib.Error:
                        success = False
                complete(success)
            # Long prompts can exceed a pipe buffer. Never block the GTK thread.
            stream.write_all_async(data, GLib.PRIORITY_DEFAULT, cancel, written, None)
        bus.call_with_unix_fd_list(DEST, PATH, IFACE, "SelectionWrite",
            GLib.Variant("(ou)", (session, serial)), GLib.VariantType.new("(h)"),
            Gio.DBusCallFlags.NONE, 2000, None, cancel, opened, None)

    def close(self):
        self.closed = True
        self.bus.signal_unsubscribe(self.signal)
        for cancel, timer in self.transfers.values():
            if not cancel.is_cancelled():
                GLib.source_remove(timer)
            cancel.cancel()
        self.transfers.clear()
        self.text = b""
