"""Small GTK desktop shell. Heavy work is never done on the GTK event thread."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from .desktop import KeyboardPortal
from .storage import ROOT, history, load_settings, save_result, save_settings, write_json, STATE

CSS = b"""
window { background: #181a1d; color: #f1f3f4; }
label { color: #f1f3f4; }
.muted { color: #b0b5bc; font-size: 12px; }
.brand { color: #c6d8d0; font-weight: 600; font-size: 12px; }
.title { font-size: 23px; font-weight: 600; }
.hud { background: #202326; border: 1px solid #41474b; border-radius: 10px; padding: 12px 16px; }
.live { font-size: 15px; color: #f4f5f6; }
button { background: #292d31; color: #eceff1; border: 1px solid #42484d; border-radius: 6px; padding: 7px 11px; text-shadow: none; }
button:hover { background: #373d42; }
button.suggested-action { background: #bad9c9; color: #14251e; border: 0; font-weight: 600; }
button.suggested-action label { color: #14251e; text-shadow: none; }
button.flat { background: transparent; border: 0; box-shadow: none; padding: 4px; }
button.flat:hover { background: #373d42; }
entry, combobox button { background: #22262a; color: #f0f2f3; border: 1px solid #42484d; border-radius: 6px; padding: 8px; }
textview, textview text { background: #202326; color: #eef1f2; }
checkbutton { padding: 5px 0; }
separator { background: #31394b; }
"""


def label(text="", style=None):
    widget = Gtk.Label(label=text, xalign=0)
    widget.set_line_wrap(True)
    widget.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    widget.set_max_width_chars(54)
    if style:
        widget.get_style_context().add_class(style)
    return widget


def button(text, callback, accent=False):
    widget = Gtk.Button(label=text)
    widget.connect("clicked", lambda *_: callback())
    if accent:
        widget.get_style_context().add_class("suggested-action")
    return widget


def icon_button(icon, title, callback):
    widget = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.MENU)
    widget.get_style_context().add_class("flat")
    widget.set_tooltip_text(title)
    widget.get_accessible().set_name(title)
    widget.set_can_focus(False)
    widget.connect("clicked", lambda *_: callback())
    return widget


class Worker:
    def __init__(self, python, receive):
        self.receive, self.closed = receive, False
        self.latest_partial = None
        self.lock = threading.Lock()
        self.process = subprocess.Popen([python, "-u", "-m", "GLYPHWHISPER.controller"],
            cwd=ROOT.parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
            bufsize=1, start_new_session=True)
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()
        self.poll = GLib.timeout_add(80, self._flush)

    def send(self, action, **values):
        if self.closed:
            return
        try:
            self.process.stdin.write(json.dumps({"action": action, **values}) + "\n")
            self.process.stdin.flush()
        except (OSError, BrokenPipeError):
            self.receive({"kind": "error", "message": "Recognition worker stopped. Restart the app."})

    def _read(self):
        for line in self.process.stdout:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("kind") == "partial":
                # Never replay a backlog of stale text when the UI becomes available.
                with self.lock:
                    self.latest_partial = event
            else:
                GLib.idle_add(self._deliver, event)
        if not self.closed:
            GLib.idle_add(self._deliver, {"kind": "error", "message": "Recognition worker exited. Restart the app."})

    def _deliver(self, event):
        if not self.closed:
            self.receive(event)
        return False

    def _flush(self):
        with self.lock:
            event, self.latest_partial = self.latest_partial, None
        if event and not self.closed:
            self.receive(event)
        return not self.closed

    def close(self):
        self.send("quit")
        self.closed = True
        GLib.source_remove(self.poll)
        # Do not block GTK while native inference winds down. Kill only our group.
        def reap():
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(self.process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(self.process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
        threading.Thread(target=reap, daemon=False).start()


class Hud(Gtk.Window):
    def __init__(self, app):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("Glyph Whisper · overlay")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.NOTIFICATION)
        self.stick()
        self.set_default_size(420, 126)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        box.get_style_context().add_class("hud")
        self.add(box)
        top = Gtk.Box(spacing=12)
        top.pack_start(label("Glyph Whisper", "brand"), True, True, 0)
        self.copy_button = icon_button("edit-copy-symbolic", "Copy text", app.copy)
        self.copy_button.set_sensitive(False)
        top.pack_end(icon_button("emblem-system-symbolic", "Settings", app.show_settings), False, False, 0)
        top.pack_end(self.copy_button, False, False, 0)
        self.spinner = Gtk.Spinner()
        top.pack_end(self.spinner, False, False, 0)
        box.pack_start(top, False, False, 0)
        self.words = label("Speak your next idea.", "live")
        self.words.set_max_width_chars(42)
        self.words.set_lines(3)
        self.words.set_ellipsize(Pango.EllipsizeMode.START)
        box.pack_start(self.words, False, False, 0)
        self.status = label("Click BOOT to start", "muted")
        self.status.set_max_width_chars(46)
        box.pack_start(self.status, False, False, 0)
        self.connect("size-allocate", lambda *_: self.position())

    def position(self):
        display = self.get_display()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        if not monitor:
            return
        rect = monitor.get_workarea()
        width, height = self.get_size()
        self.move(rect.x + (rect.width - width) // 2, rect.y + rect.height - height - 30)

    def update(self, message, text=None, busy=False):
        self.status.set_text(message)
        if text is not None:
            self.words.set_text(text[-1100:] or "Listening for your thoughts…")
            self.copy_button.set_sensitive(bool(text))
        self.spinner.start() if busy else self.spinner.stop()
        self.show_all()
        self.position()


class App(Gtk.Application):
    def __init__(self, worker_python, smoke=None):
        # Keep the app ID/package stable so old launchers cannot start two receivers.
        super().__init__(application_id="com.pcbcupid.VoicingTheAI" + (".Smoke" if smoke else ""),
                         flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.worker_python, self.smoke = worker_python, smoke
        self.window = self.hud = self.worker = None
        self.config = load_settings()
        self.raw = self.prompt = ""
        self.recording_id = None
        self.generation = 0
        self.eligible = False
        self.busy = self.connected = False
        self.hide_timer = None
        self.copy_focus_handler = None
        self.tuck_when_ready = False
        self.portal = KeyboardPortal(self.permission_changed)
        self.connect("activate", self.activate_app)
        self.connect("shutdown", self.shutdown_app)

    def activate_app(self, *_):
        if self.window:
            self.show_settings()
            return
        self.hold()
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        GLib.set_application_name("Glyph Whisper")
        self.window = Gtk.ApplicationWindow(application=self, title="Glyph Whisper")
        self.window.set_default_size(460, 400)
        self.window.connect("delete-event", self.hide_settings)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.window.add(scroller)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=24)
        scroller.add(root)
        root.pack_start(label("Glyph Whisper", "title"), False, False, 0)
        root.pack_start(label("Click BOOT. Speak. Click again to insert.\nYour prompt stays unsent.", "muted"), False, False, 0)
        self.board = self.entry(root, "Glyph IP address", self.config["board"], "192.168.1.42:8080")
        self.auto = Gtk.CheckButton(label="Insert at cursor when finished")
        self.auto.set_active(self.config.get("auto_insert", True))
        root.pack_start(self.auto, False, False, 0)
        self.permission = label("Connect will ask your desktop to allow text insertion.", "muted")
        root.pack_start(self.permission, False, False, 0)
        self.permission_button = button("Enable insertion", self.enable_permission)
        self.permission_button.set_no_show_all(True)
        root.pack_start(self.permission_button, False, False, 0)
        self.status = label("Connect once, then use the button on your Glyph.", "muted")
        root.pack_start(self.status, False, False, 0)
        self.connect_button = button("Connect", self.connect_board, True)
        root.pack_start(self.connect_button, False, False, 0)
        self.advanced = Gtk.Expander(label="Settings")
        root.pack_start(self.advanced, False, False, 0)
        settings = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=12)
        self.advanced.add(settings)
        row = Gtk.Box(spacing=8)
        self.model_dir = Gtk.Entry(text=self.config["model_dir"])
        self.model_dir.set_hexpand(True)
        settings.pack_start(label("Local speech model", "muted"), False, False, 0)
        row.pack_start(self.model_dir, True, True, 0)
        row.pack_end(button("Browse", self.choose_model), False, False, 0)
        settings.pack_start(row, False, False, 0)
        settings.pack_start(label("Prompt polishing", "muted"), False, False, 0)
        self.mode = Gtk.ComboBoxText()
        for key, name in (("cleanup", "Basic cleanup · offline"),
                          ("ollama", "Ollama · local AI"),
                          ("deepseek", "DeepSeek · cloud text")):
            self.mode.append(key, name)
        self.mode.set_active_id(self.config["polisher"])
        settings.pack_start(self.mode, False, False, 0)
        self.ai_settings = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.ai_settings.set_no_show_all(True)
        settings.pack_start(self.ai_settings, False, False, 0)
        self.llm_model = self.entry(self.ai_settings, "AI model name", self.config["llm_model"], "Installed model / provider model ID")
        self.cloud_settings = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.cloud_settings.set_no_show_all(True)
        self.ai_settings.pack_start(self.cloud_settings, False, False, 0)
        self.api_key = self.entry(self.cloud_settings, "DeepSeek API key · this session only", "", "Only needed for DeepSeek")
        self.api_key.set_visibility(False)
        self.consent = Gtk.CheckButton(label="Allow sending transcript text to DeepSeek")
        self.cloud_settings.pack_start(self.consent, False, False, 0)
        self.mode.connect("changed", self.mode_changed)
        self.shortcut = Gtk.ComboBoxText()
        self.shortcut.append("ctrl-v", "Ctrl+V · browser / editor")
        self.shortcut.append("ctrl-shift-v", "Ctrl+Shift+V · terminal")
        self.shortcut.set_active_id(self.config.get("shortcut", "ctrl-v"))
        settings.pack_start(label("Paste shortcut", "muted"), False, False, 0)
        settings.pack_start(self.shortcut, False, False, 0)
        settings.pack_start(label("Keep the destination field focused. Insertion replaces your clipboard, never presses Enter, and never submits. Audio stays local.", "muted"), False, False, 0)
        actions = Gtk.Box(spacing=8)
        actions.pack_start(button("History", self.show_history), False, False, 0)
        actions.pack_start(button("Quit", self.quit), False, False, 0)
        self.disconnect_button = button("Disconnect Glyph", self.disconnect)
        actions.pack_start(self.disconnect_button, False, False, 0)
        settings.pack_start(actions, False, False, 0)
        self.hud = Hud(self)
        self.window.show_all()
        self.mode_changed()
        if self.smoke:
            self._smoke_test()

    def entry(self, parent, title, text, placeholder):
        parent.pack_start(label(title, "muted"), False, False, 0)
        item = Gtk.Entry(text=text)
        item.set_placeholder_text(placeholder)
        parent.pack_start(item, False, False, 0)
        return item

    def mode_changed(self, *_):
        mode = self.mode.get_active_id()
        self.ai_settings.show_all()
        self.ai_settings.set_visible(mode != "cleanup")
        self.cloud_settings.show_all()
        self.cloud_settings.set_visible(mode == "deepseek")

    def choose_model(self):
        dialog = Gtk.FileChooserDialog(title="Select the extracted Parakeet model folder", parent=self.window,
                                       action=Gtk.FileChooserAction.SELECT_FOLDER)
        dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Select folder", Gtk.ResponseType.OK)
        if dialog.run() == Gtk.ResponseType.OK:
            self.model_dir.set_text(dialog.get_filename())
        dialog.destroy()

    def enable_permission(self):
        from gi.repository import GdkX11
        parent = "x11:" + format(self.window.get_window().get_xid(), "x")
        self.portal.enable(parent)

    def permission_changed(self, ready, message):
        if self.window:
            self.permission.set_text(message)
            self.permission_button.set_label("Insertion enabled" if ready else "Enable insertion")
            self.permission_button.set_sensitive(not ready and not self.portal.pending)
            self.permission_button.set_visible(not ready and not self.portal.pending)
            self.maybe_tuck()

    def maybe_tuck(self):
        if self.connected and self.tuck_when_ready and not self.portal.pending:
            self.window.hide()
            self.tuck_when_ready = False
            message = "Ready · focus a text box, then click BOOT"
            if self.config["auto_insert"] and not self.portal.insertion_ready:
                message = "Copy mode · enable insertion in Settings"
            self.hud.update(message, "Speak your next idea.")
            self.hide_later()

    def show_settings(self):
        self.generation += 1
        self.eligible = False
        self.window.show_all()
        self.window.present()
        self.mode_changed()

    def hide_settings(self, *_):
        self.window.hide()
        return True

    def connect_board(self):
        if self.busy:
            self.status.set_text("Click BOOT to finish before reconnecting.")
            return
        from .protocol import endpoint
        config = {"board": self.board.get_text().strip(), "model_dir": self.model_dir.get_text().strip(),
                  "polisher": self.mode.get_active_id(), "llm_model": self.llm_model.get_text().strip(),
                  "api_key": self.api_key.get_text(), "cloud_consent": self.consent.get_active(),
                  "auto_insert": self.auto.get_active(), "shortcut": self.shortcut.get_active_id()}
        try:
            endpoint(config["board"])
            from .engine import model_files
            model_files(config["model_dir"])
            if config["polisher"] != "cleanup":
                from .polish import request
                request(config, "Validate configuration only; this text is never sent.")
            save_settings(config)
            self.config = config
            self.connected = False
            self.tuck_when_ready = True
            self.generation += 1
            self.eligible = False
            self.recording_id = None
            if not self.worker:
                self.worker = Worker(self.worker_python, self.receive)
            self.worker.send("connect", config=config)
            self.connect_button.set_sensitive(False)
            self.status.set_text("Preparing local speech recognition…")
            if config["auto_insert"] and not self.portal.insertion_ready:
                self.enable_permission()
        except (ValueError, OSError) as error:
            self.status.set_text(str(error))

    def cancel(self):
        self.generation += 1
        self.eligible = False
        if self.worker:
            self.worker.send("cancel")
        self.hud.update("Cancelled · nothing will be inserted", self.raw, False)

    def disconnect(self):
        self.cancel()
        self.connected = False
        if self.worker:
            self.worker.send("disconnect")
        self.connect_button.set_sensitive(True)

    def copy(self):
        text = self.prompt or self.raw
        if text:
            # Copy is an explicit alternative to auto-insert, not a second paste.
            self.generation += 1
            self.eligible = False
            if self.copy_focus_handler:
                self.window.disconnect(self.copy_focus_handler)
                self.copy_focus_handler = None
            if self.portal.insertion_ready:
                self.portal.clipboard.set_text(text, lambda ok, message:
                    self.hud.update("Copied · paste where you want it" if ok else message, text))
            else:
                # Focus our own window before claiming the XWayland selection.
                # Never activate the destination or generate input without permission.
                self.show_settings()
                generation = self.generation
                def when_focused(window, event):
                    window.disconnect(self.copy_focus_handler)
                    self.copy_focus_handler = None
                    if generation == self.generation:
                        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)
                        self.status.set_text("Copied · return to your text box and paste.")
                    return False
                if self.window.is_active():
                    Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)
                    self.status.set_text("Copied · return to your text box and paste.")
                else:
                    self.copy_focus_handler = self.window.connect("focus-in-event", when_focused)

    def receive(self, event):
        kind = event.get("kind")
        if kind == "start":
            self.generation += 1
            self.recording_id = event["id"]
            self.raw = self.prompt = ""
            self.busy = True
            self.eligible = self.portal.insertion_ready and not self.window.get_visible()
            self.hud.update("Listening · click BOOT again to finish", "", True)
        elif kind == "partial":
            if event["id"] == self.recording_id and self.busy:
                self.raw = event["text"]
                self.hud.update("Listening · click BOOT again to finish", self.raw, True)
        elif kind == "final":
            if event["id"] == self.recording_id:
                self.raw = event["text"]
                self.busy = False
        elif kind == "result":
            if event["id"] != self.recording_id:
                return
            self.raw, self.prompt = event["raw"], event["prompt"]
            self.busy = False
            if not self.store(self.raw, self.prompt):
                return
            self.hud.update("Prompt ready", self.prompt)
            if self.config["auto_insert"] and self.eligible and self.portal.insertion_ready and not self.window.get_visible():
                generation = self.generation
                self.hud.update("Inserting at your cursor…", self.prompt)
                GLib.idle_add(self.insert, generation, self.prompt)
            else:
                self.hud.update("Ready to copy · enable insertion and focus a text box before BOOT", self.prompt)
        elif kind == "error":
            self.generation += 1
            self.eligible = self.busy = False
            if event.get("raw"):
                self.raw = event["raw"]
                self.store(self.raw, "", "interrupted")
            self.status.set_text(event["message"])
            self.connect_button.set_sensitive(True)
            self.hud.update(event["message"], self.raw or None)
        elif kind == "status":
            state, message = event["state"], event["message"]
            self.status.set_text(message)
            if state == "ready":
                self.connected = True
                self.connect_button.set_sensitive(True)
                self.maybe_tuck()
            elif state in ("cancelled", "empty", "disconnected"):
                self.busy = False
                self.hud.update(message)
            elif state in ("polishing", "finalizing", "stopping", "waiting", "listening"):
                self.hud.update(message, busy=True)

    def store(self, raw, prompt, state="complete"):
        try:
            save_result(raw, prompt, state)
            return True
        except OSError:
            self.hud.update("Could not save locally. Your words remain here—use Copy.", prompt or raw)
            return False

    def insert(self, generation, text):
        def is_current():
            return (generation == self.generation and not self.window.get_visible()
                    and not self.busy and self.portal.insertion_ready)
        if not self.eligible or not is_current():
            return False
        # A multi-line clipboard can execute commands in some terminals. Automatic
        # insertion is always one line, no ESC/control chars and no trailing newline.
        from .polish import basic_cleanup
        single_line = basic_cleanup(text)
        self.eligible = False  # At most one injection attempt per result.
        def done(ok, message):
            if generation == self.generation:
                self.hud.update(message, text)
                if ok:
                    self.hide_later()
        self.portal.paste(self.config["shortcut"], done, text=single_line, is_current=is_current)
        return False

    def hide_later(self):
        if self.hide_timer:
            GLib.source_remove(self.hide_timer)
        generation = self.generation
        def hide():
            self.hide_timer = None
            if generation == self.generation and not self.busy:
                self.hud.hide()
            return False
        self.hide_timer = GLib.timeout_add_seconds(4, hide)

    def show_history(self):
        self.generation += 1
        self.eligible = False
        dialog = Gtk.Dialog(title="Recent prompts · stored only on this computer", transient_for=self.window)
        dialog.set_default_size(640, 500)
        dialog.add_button("Close", Gtk.ResponseType.CLOSE)
        box = dialog.get_content_area()
        view = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=15, right_margin=15)
        scroll = Gtk.ScrolledWindow()
        scroll.add(view)
        box.pack_start(scroll, True, True, 0)
        def refresh():
            view.get_buffer().set_text("\n\n────────────\n\n".join(
                f"{item['time']} · {item['state']}\n\n{item['prompt'] or item['raw']}"
                for item in reversed(history())) or "No prompts yet.")
        def clear():
            confirm = Gtk.MessageDialog(transient_for=dialog, modal=True, message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.OK_CANCEL, text="Delete all locally saved prompts?")
            if confirm.run() == Gtk.ResponseType.OK:
                try:
                    write_json(STATE / "history.json", [])
                    refresh()
                except OSError:
                    self.status.set_text("Could not delete local history.")
            confirm.destroy()
        box.pack_start(button("Clear local history…", clear), False, False, 10)
        refresh()
        dialog.show_all()
        dialog.run()
        dialog.destroy()

    def _smoke_test(self):
        # Own UI only: no board/network, provider, clipboard or keyboard permissions.
        self.board.set_text("192.168.1.42:8080")
        self.window.present()
        self.board.grab_focus()
        self.hud.update("Listening · click BOOT again to finish", "Build a simple landing page for my project. Keep it fast, accessible, and easy to maintain.", True)
        def capture():
            pixbuf = Gdk.pixbuf_get_from_window(self.hud.get_window(), 0, 0, *self.hud.get_size())
            pixbuf.savev(str(Path(self.smoke).resolve()), "png", [], [])
            settings_image = Path(self.smoke).with_name(Path(self.smoke).stem + "-settings.png")
            pixbuf = Gdk.pixbuf_get_from_window(self.window.get_window(), 0, 0, *self.window.get_size())
            pixbuf.savev(str(settings_image.resolve()), "png", [], [])
            def controls(widget):
                if isinstance(widget, Gtk.Button):
                    return [widget.get_accessible().get_name()]
                return [name for child in widget.get_children() for name in controls(child)] if isinstance(widget, Gtk.Container) else []
            print(json.dumps({"overlay_accepts_focus": self.hud.get_accept_focus(),
                              "focus_on_map": self.hud.get_focus_on_map(), "size": list(self.hud.get_size()),
                              "title": self.window.get_title(), "settings_collapsed": not self.advanced.get_expanded(),
                              "overlay_controls": controls(self.hud),
                              "settings_still_active": self.window.is_active(), "position": list(self.hud.get_position())}))
            self.quit()
            return False
        GLib.timeout_add_seconds(2, capture)

    def shutdown_app(self, *_):
        self.generation += 1
        self.portal.close()
        if self.worker:
            self.worker.close()
        if self.hud:
            self.hud.destroy()


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-python", required=True)
    parser.add_argument("--smoke-test", metavar="PNG")
    args = parser.parse_args()
    if not Gdk.Display.get_default():
        raise SystemExit("No graphical display. Launch from your Linux desktop, not sudo/SSH.")
    app = App(args.worker_python, args.smoke_test)
    return app.run(["glyph-whisper"])


if __name__ == "__main__":
    raise SystemExit(main())
