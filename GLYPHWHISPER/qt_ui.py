"""Portable, non-focusing Qt overlay. Speech stays in the existing worker process."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

from PySide6.QtCore import QLockFile, QProcess, QProcessEnvironment, QTimer, Qt
from PySide6.QtGui import QAction, QKeySequence, QTextCursor
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFileDialog,
    QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
    QPlainTextEdit, QPushButton, QScrollArea, QStyle, QSystemTrayIcon, QVBoxLayout, QWidget)

from .native_input import create_input
from .storage import ROOT, STATE, history, load_settings, save_result, save_settings, write_json

STYLE = """
QWidget { background: #181a1d; color: #f1f3f4; font-size: 13px; }
QLabel#brand { color: #bad9c9; font-size: 16px; font-weight: 600; }
QLabel#muted { color: #b5bec5; }
QPushButton, QLineEdit, QComboBox { background: #292d31; border: 1px solid #42484d;
    border-radius: 6px; padding: 7px; }
QPushButton:hover { background: #373d42; }
QPushButton:disabled { color: #818a92; }
QPushButton#connect { background: #bad9c9; color: #14251e; font-weight: 600; }
QPlainTextEdit { background: #202326; border: 0; padding: 6px; }
"""


def text_label(text, name="muted"):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setObjectName(name)
    return label


def button(text, action):
    result = QPushButton(text)
    result.clicked.connect(action)
    return result


class Worker(QProcess):
    def __init__(self, python, receive, parent):
        super().__init__(parent)
        self.receive, self.buffer, self.partial, self.closing = receive, b"", None, False
        self.setWorkingDirectory(str(ROOT.parent))
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf-8")
        self.setProcessEnvironment(env)
        self.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
        self.readyReadStandardOutput.connect(self.read)
        self.errorOccurred.connect(lambda *_: self.failed())
        self.finished.connect(lambda *_: self.failed())
        self.pending = []
        self.started.connect(self.flush_commands)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.flush_partial)
        self.timer.start(80)
        self.start(python, ["-u", "-m", "GLYPHWHISPER.controller"])

    def failed(self):
        if not self.closing:
            self.receive({"kind": "error", "message": "Speech worker stopped. Quit and reopen Glyph Whisper."})

    def send(self, action, **values):
        data = (json.dumps({"action": action, **values}, ensure_ascii=True) + "\n").encode()
        if self.state() == QProcess.ProcessState.Starting:
            if len(self.pending) < 8:
                self.pending.append(data)
            return
        if self.state() != QProcess.ProcessState.Running or self.write(data) < 0:
            self.failed()

    def flush_commands(self):
        for data in self.pending:
            self.write(data)
        self.pending.clear()

    def read(self):
        self.buffer += bytes(self.readAllStandardOutput())
        while b"\n" in self.buffer:
            line, self.buffer = self.buffer.split(b"\n", 1)
            try:
                event = json.loads(line)
                if not isinstance(event, dict):
                    continue
            except (ValueError, UnicodeError):
                continue
            if event.get("kind") == "partial":
                self.partial = event
            elif not self.closing:
                self.receive(event)
        if len(self.buffer) > 1024 * 1024:
            self.buffer = b""
            self.failed()

    def flush_partial(self):
        event, self.partial = self.partial, None
        if event and not self.closing:
            self.receive(event)

    def close_worker(self):
        self.send("quit")
        self.closing = True
        self.timer.stop()
        self.closeWriteChannel()
        # Only shutdown waits; normal UI/network/inference never block each other.
        if not self.waitForFinished(3500):
            self.terminate()
            if not self.waitForFinished(1500):
                self.kill()
                self.waitForFinished(1000)


class Hud(QWidget):
    def __init__(self, app):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if sys.platform == "darwin":
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setWindowTitle("Glyph Whisper · overlay")
        self.setFixedSize(440, 158)
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(text_label("Glyph Whisper", "brand"), 1)
        self.copy_button = button("Copy", app.copy)
        self.copy_button.setEnabled(False)
        settings = button("Settings", app.show_settings)
        for control in (self.copy_button, settings):
            control.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            top.addWidget(control)
        layout.addLayout(top)
        self.words = QPlainTextEdit()
        self.words.setReadOnly(True)
        self.words.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.words, 1)
        self.status = text_label("Click BOOT to start")
        layout.addWidget(self.status)

    def update_text(self, message, text=None):
        self.status.setText(message)
        if text is not None:
            self.words.setPlainText(text[-1500:] or "Listening for your thoughts…")
            self.words.moveCursor(QTextCursor.MoveOperation.End)
            self.copy_button.setEnabled(bool(text))
        screen = QApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            self.move(area.x() + (area.width() - self.width()) // 2,
                      area.bottom() - self.height() - 24)
        self.show()  # Never activateWindow()/raise_() on the recording overlay.


class App(QMainWindow):
    def __init__(self, python, smoke=None):
        super().__init__()
        self.python, self.smoke = python, smoke
        self.config = load_settings() if not smoke else {"board": "", "model_dir": "", "polisher": "cleanup"}
        self.worker = self.input = None
        self.raw = self.prompt = ""
        self.recording_id = self.target = None
        self.generation = 0
        self.busy = self.eligible = self.connected = False
        self.quitting = False
        self.tuck_when_ready = False
        self.setWindowTitle("Glyph Whisper")
        quit_action = QAction("Quit Glyph Whisper", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        quit_action.setMenuRole(QAction.MenuRole.QuitRole)
        quit_action.triggered.connect(self.quit_app)
        self.addAction(quit_action)
        self.resize(480, 440)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.setCentralWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.addWidget(text_label("Glyph Whisper", "brand"))
        layout.addWidget(text_label("Click BOOT. Speak. Click again to insert.\nYour prompt stays unsent."))
        form = QFormLayout()
        self.board = QLineEdit(self.config.get("board", ""))
        self.board.setPlaceholderText("192.168.1.42:8080")
        form.addRow("Glyph IP address", self.board)
        layout.addLayout(form)
        self.auto = QCheckBox("Insert at cursor when finished")
        self.auto.setChecked(self.config.get("auto_insert", True))
        layout.addWidget(self.auto)
        self.permission = text_label("Connect will prepare text insertion; Copy is always available.")
        layout.addWidget(self.permission)
        self.status = text_label("Connect once, then use the button on your Glyph.")
        layout.addWidget(self.status)
        self.connect_button = button("Connect", self.connect_board)
        self.connect_button.setObjectName("connect")
        layout.addWidget(self.connect_button)
        self.settings = QWidget()
        advanced = button("Settings ▾", lambda: self.settings.setVisible(not self.settings.isVisible()))
        layout.addWidget(advanced)
        layout.addWidget(self.settings)
        fields = QFormLayout(self.settings)
        row = QHBoxLayout()
        self.model = QLineEdit(self.config.get("model_dir", ""))
        row.addWidget(self.model)
        row.addWidget(button("Browse", self.choose_model))
        fields.addRow("Local model", row)
        self.mode = QComboBox()
        for key, title in (("cleanup", "Basic cleanup · offline"), ("ollama", "Ollama · local AI"), ("deepseek", "DeepSeek · cloud text")):
            self.mode.addItem(title, key)
        self.mode.setCurrentIndex(max(0, self.mode.findData(self.config.get("polisher", "cleanup"))))
        fields.addRow("Prompt polishing", self.mode)
        self.llm = QLineEdit(self.config.get("llm_model", ""))
        fields.addRow("AI model name", self.llm)
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("This session only")
        fields.addRow("DeepSeek API key", self.key)
        self.consent = QCheckBox("Allow sending transcript text to DeepSeek")
        fields.addRow(self.consent)
        self.mode.currentIndexChanged.connect(self.mode_changed)
        self.shortcut = QComboBox()
        choices = (("cmd-v", "Cmd+V · all apps"),) if sys.platform == "darwin" else (
            ("ctrl-v", "Ctrl+V · browser/editor"), ("ctrl-shift-v", "Ctrl+Shift+V · terminal"))
        for value, title in choices:
            self.shortcut.addItem(title, value)
        self.shortcut.setCurrentIndex(max(0, self.shortcut.findData(self.config.get("shortcut", "ctrl-v"))))
        fields.addRow("Paste shortcut", self.shortcut)
        fields.addRow(text_label("Keep the destination focused. Insertion replaces the clipboard, never presses Enter, and never submits."))
        actions = QHBoxLayout()
        for title, action in (("History", self.show_history), ("Disconnect", self.disconnect), ("Quit", self.quit_app)):
            actions.addWidget(button(title, action))
        fields.addRow(actions)
        self.settings.hide()
        self.mode_changed()
        self.hud = Hud(self)
        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.hud.hide)
        self.guard_timer = QTimer(self)
        self.guard_timer.timeout.connect(self.check_target)
        self.guard_timer.start(750)
        self.tray = None
        if not smoke and QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaVolume), self)
            self.tray.setToolTip("Glyph Whisper")
            menu = QMenu()
            for title, action in (("Settings", self.show_settings), ("Quit", self.quit_app)):
                item = QAction(title, menu)
                item.triggered.connect(action)
                menu.addAction(item)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(lambda *_: self.show_settings())
            self.tray.show()

    def mode_changed(self):
        mode = self.mode.currentData()
        self.llm.setEnabled(mode != "cleanup")
        self.key.setEnabled(mode == "deepseek")
        self.consent.setEnabled(mode == "deepseek")

    def choose_model(self):
        chosen = QFileDialog.getExistingDirectory(self, "Select extracted Parakeet streaming model", self.model.text())
        if chosen:
            self.model.setText(chosen)

    def invalidate(self):
        self.generation += 1
        self.eligible, self.target = False, None

    def show_settings(self):
        self.invalidate()
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        if self.quitting:
            event.accept()
            return
        self.invalidate()
        self.hide()
        event.ignore()  # Tray/start command can reopen it while receiving.

    def quit_app(self):
        self.quitting = True
        QApplication.instance().quit()

    def connect_board(self):
        if self.busy:
            self.status.setText("Click BOOT to finish before reconnecting.")
            return
        config = dict(board=self.board.text().strip(), model_dir=self.model.text().strip(),
                      polisher=self.mode.currentData(), llm_model=self.llm.text().strip(),
                      api_key=self.key.text(), cloud_consent=self.consent.isChecked(),
                      auto_insert=self.auto.isChecked(), shortcut=self.shortcut.currentData())
        try:
            from .protocol import endpoint
            from .engine import model_files
            from .polish import request
            endpoint(config["board"])
            model_files(config["model_dir"])
            if config["polisher"] != "cleanup":
                request(config, "Validate configuration only; never sent.")
            save_settings(config)
        except (OSError, ValueError) as error:
            self.status.setText(str(error))
            return
        self.invalidate()
        self.config, self.recording_id, self.connected = config, None, False
        self.tuck_when_ready = True
        if config["auto_insert"]:
            try:
                self.input = create_input()
                self.permission.setText(self.input.enable())
            except Exception:
                self.input = None
                self.permission.setText("Insertion unavailable. Use Copy. On Wayland try --ui gtk; see platform setup in README.")
        if not self.worker:
            self.worker = Worker(self.python, self.receive, self)
        self.worker.send("connect", config=config)
        self.connect_button.setEnabled(False)
        self.status.setText("Preparing local Parakeet…")

    def disconnect(self):
        self.invalidate()
        self.busy = self.connected = False
        if self.worker:
            self.worker.send("cancel")
            self.worker.send("disconnect")
        self.connect_button.setEnabled(True)

    def current_target(self):
        try:
            return self.input.target() if self.input else None
        except Exception:
            return None

    def check_target(self):
        # Invalidate permanently, not a paste queued to run after screen unlock.
        if self.eligible and (self.isVisible() or self.current_target() != self.target):
            self.invalidate()

    def copy(self):
        self.invalidate()
        if text := self.prompt or self.raw:
            if os.environ.get("WAYLAND_DISPLAY") or os.environ.get("XDG_SESSION_TYPE") == "wayland":
                # A native Wayland clipboard write needs an explicit foreground
                # interaction. Copy may focus our window; auto-insert never does.
                self.show_settings()
            QApplication.clipboard().setText(text)
            self.hud.update_text("Copied · paste where you want it", text)

    def store(self, raw, prompt, state="complete"):
        try:
            save_result(raw, prompt, state)
            return True
        except OSError:
            self.hud.update_text("Could not save locally. Use Copy.", prompt or raw)
            return False

    def receive(self, event):
        kind = event.get("kind")
        if kind == "start":
            self.hide_timer.stop()
            self.invalidate()
            self.recording_id = event["id"]
            self.raw = self.prompt = ""
            self.busy = True
            self.target = self.current_target() if self.config["auto_insert"] and not self.isVisible() else None
            self.eligible = bool(self.target)
            self.hud.update_text("Listening · click BOOT again to finish", "")
        elif kind in ("partial", "final", "result") and event.get("id") == self.recording_id:
            if kind == "partial" and self.busy:
                self.raw = event["text"]
                self.hud.update_text("Listening · click BOOT again to finish", self.raw)
            elif kind == "final":
                self.raw, self.busy = event["text"], False
            elif kind == "result":
                self.raw, self.prompt, self.busy = event["raw"], event["prompt"], False
                if self.store(self.raw, self.prompt):
                    self.hud.update_text("Prompt ready · Copy available", self.prompt)
                    generation = self.generation
                    QTimer.singleShot(0, lambda: self.insert(generation, self.prompt))
        elif kind == "error":
            self.invalidate()
            self.busy = False
            if event.get("raw"):
                self.raw, self.prompt = event["raw"], ""
                self.store(self.raw, "", "interrupted")
            self.status.setText(event["message"])
            self.connect_button.setEnabled(True)
            self.hud.update_text(event["message"], self.prompt or self.raw)
        elif kind == "status":
            state, message = event["state"], event["message"]
            self.status.setText(message)
            if state == "ready":
                self.connected = True
                self.connect_button.setEnabled(True)
                if self.tuck_when_ready:
                    self.hide()
                    self.tuck_when_ready = False
                self.hud.update_text("Ready · focus a text box, then click BOOT", self.prompt or "Speak your next idea.")
                self.hide_timer.start(4000)
            elif state in ("cancelled", "empty", "disconnected"):
                self.invalidate()
                self.busy = False
                self.hud.update_text(message)
            elif state in ("polishing", "finalizing", "stopping", "waiting", "listening"):
                self.hud.update_text(message)

    def insert(self, generation, text):
        if not self.eligible or generation != self.generation or self.busy or self.isVisible():
            return
        self.eligible = False  # Exactly one attempt; never retry an ambiguous paste.
        try:
            if not self.target or self.current_target() != self.target:
                raise RuntimeError("Focus changed or desktop locked. Use Copy.")
            from .polish import basic_cleanup
            QApplication.clipboard().setText(basic_cleanup(text))
            # Let clipboard ownership settle. Re-check context after this turn,
            # so Settings/new recordings cannot turn a delayed paste into a race.
            QTimer.singleShot(60, lambda: self.finish_insert(generation, text))
        except Exception as error:
            self.hud.update_text(str(error) if isinstance(error, RuntimeError) else "Insertion failed. Use Copy; check the target before pasting again.", text)

    def finish_insert(self, generation, text):
        if generation != self.generation or self.busy or self.isVisible():
            return
        try:
            if not self.target or self.current_target() != self.target:
                raise RuntimeError("Focus changed or desktop locked. Use Copy.")
            self.input.paste(self.config["shortcut"], self.target)
            self.hud.update_text("Paste shortcut sent · review before submitting", text)
            self.hide_timer.start(4000)
        except Exception as error:
            self.hud.update_text(str(error) if isinstance(error, RuntimeError) else "Insertion failed. Use Copy; check the target before pasting again.", text)

    def show_history(self):
        self.invalidate()
        dialog = QDialog(self)
        dialog.setWindowTitle("Recent prompts · local only")
        dialog.resize(600, 460)
        layout = QVBoxLayout(dialog)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        layout.addWidget(view)
        def refresh():
            view.setPlainText("\n\n────────\n\n".join(
                f"{item.get('time', '')} · {item.get('state', '')}\n{item.get('prompt') or item.get('raw', '')}"
                for item in reversed(history())) or "No prompts yet.")
        def clear():
            if QMessageBox.question(dialog, "Delete history", "Delete all locally saved prompts?") == QMessageBox.StandardButton.Yes:
                try:
                    write_json(STATE / "history.json", [])
                    refresh()
                except OSError:
                    view.setPlainText("Could not delete local history.")
        layout.addWidget(button("Clear local history…", clear))
        layout.addWidget(button("Close", dialog.accept))
        refresh()
        dialog.exec()

    def shutdown(self):
        self.invalidate()
        self.guard_timer.stop()
        self.hide_timer.stop()
        if self.worker:
            self.worker.close_worker()
        self.hud.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-python", required=True)
    parser.add_argument("--smoke-test")
    args = parser.parse_args()
    app = QApplication([sys.argv[0]])
    app.setApplicationName("Glyph Whisper")
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(STYLE)
    # Per-checkout, user-only local IPC sends only "show", never audio or keys.
    name = "glyph-whisper-" + hashlib.sha256(str(ROOT).encode()).hexdigest()[:24]
    server = QLocalServer()
    instance_lock = None
    if not args.smoke_test:
        probe = QLocalSocket()
        probe.connectToServer(name)
        if probe.waitForConnected(500):
            probe.write(b"show\n")
            probe.waitForBytesWritten(500)
            return 0
        STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
        instance_lock = QLockFile(str(STATE / "qt-instance.lock"))
        instance_lock.setStaleLockTime(0)  # Recover dead processes, never a merely old live lock.
        if not instance_lock.tryLock(0):
            raise SystemExit("Glyph Whisper is starting or already running. Wait a moment and run the command again.")
        QLocalServer.removeServer(name)  # Lock proves this cannot unlink a live peer.
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not server.listen(name):
            raise SystemExit("Glyph Whisper may already be running. Close it before starting another instance.")
    window = App(args.worker_python, args.smoke_test)
    def activate():
        connection = server.nextPendingConnection()
        if connection:
            connection.disconnectFromServer()
            connection.deleteLater()
            window.show_settings()
    server.newConnection.connect(activate)
    app.aboutToQuit.connect(window.shutdown)
    window.show()
    if args.smoke_test:
        window.hud.update_text("Listening · click BOOT again to finish", "Build a simple, accessible page for my project.")
        def capture():
            destination = Path(args.smoke_test)
            if not window.hud.grab().save(str(destination)):
                raise RuntimeError("Could not save preview")
            window.grab().save(str(destination.with_name(destination.stem + "-settings.png")))
            print(json.dumps({"title": window.windowTitle(), "overlay_no_focus": bool(window.hud.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus), "settings_collapsed": not window.settings.isVisible()}))
            window.quit_app()
        QTimer.singleShot(300, capture)
    result = app.exec()
    server.close()
    if instance_lock:
        instance_lock.unlock()
    return result


if __name__ == "__main__":
    raise SystemExit(main())
