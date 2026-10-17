"""Select a native desktop shell without changing shared speech environments."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def python_candidates():
    override = os.environ.get("GLYPHWHISPER_PYTHON") or os.environ.get("VOICING_AI_PYTHON")
    suffix = "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    return ([Path(override)] if override else []) + [
        ROOT / ".venv" / suffix, ROOT.parent / ".tools/local-stt-venv" / suffix,
        ROOT.parent / ".tools/web-venv" / suffix, ROOT.parent / ".venv" / suffix,
        Path(sys.executable)]


def supports(python, check):
    if not Path(python).is_file():
        return False
    try:
        return subprocess.run([str(python), "-c", check], capture_output=True, timeout=15).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def worker_python():
    required = dict(line.split("==") for line in (ROOT / "requirements.txt").read_text().splitlines() if line)
    check = "from importlib.metadata import version; assert all(version(k)==v for k,v in " + repr(required) + ".items())"
    for python in python_candidates():
        if supports(python, check):
            return str(python)
    raise ValueError("Speech dependencies missing. Run GLYPHWHISPER/install.cmd (Windows) or bash GLYPHWHISPER/install.sh (Linux/macOS).")


def select_ui(requested):
    gtk_python = "/usr/bin/python3"
    gtk_check = "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk, GdkX11"
    # Preserve the known-working GNOME portal path on any distro, not just Fedora.
    prefer_gtk = sys.platform.startswith("linux") and "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
    if requested == "gtk" or (requested == "auto" and prefer_gtk):
        if sys.platform.startswith("linux") and supports(gtk_python, gtk_check):
            return "gtk", gtk_python
        if requested == "gtk":
            raise ValueError("GTK needs Linux, Python GObject/GTK3 and XWayland. See the Linux section in GLYPHWHISPER/README.md.")
    for python in python_candidates():
        if supports(python, "from PySide6 import QtWidgets, QtNetwork"):
            return "qt", str(python)
    raise ValueError("Portable UI missing. Run the Glyph Whisper installer, or --ui gtk on a prepared GNOME Linux desktop.")


def main():
    parser = argparse.ArgumentParser(description="Glyph Whisper · Windows, macOS and Linux prompt dictation")
    parser.add_argument("--ui", choices=("auto", "gtk", "qt"), default="auto", help="Auto preserves GNOME's portal UI; other desktops use Qt")
    parser.add_argument("--doctor", action="store_true", help="Check dependencies without opening a window or connecting to anything")
    parser.add_argument("--smoke-test", metavar="PNG", help="Render our own overlay to PNG; no input/network activity")
    args = parser.parse_args()
    python = worker_python()
    ui, ui_python = select_ui(args.ui)
    if args.doctor:
        print("Desktop UI: " + ui + "\nUI runtime: " + ui_python + "\nSpeech runtime: " + python)
        print("Desktop: " + os.environ.get("XDG_CURRENT_DESKTOP", "unknown"))
        print("Session: " + os.environ.get("XDG_SESSION_TYPE", "unknown"))
        if sys.platform.startswith("linux"):
            print("Display: " + ("available" if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY") else "missing"))
        sys.path.insert(0, str(ROOT.parent))
        from GLYPHWHISPER.storage import discover_model
        print("Parakeet folder: " + (discover_model() or "choose it in Settings"))
        print("No model loaded, no board connection, no desktop permission requested.")
        return 0
    # GNOME Wayland does not let arbitrary native Wayland windows choose their
    # position. XWayland supplies the non-focusing bottom overlay. Input goes via
    # the portal, so native Wayland target applications are supported as well.
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    if ui == "gtk":
        env["GDK_BACKEND"] = "x11"
    command = [ui_python, "-m", "GLYPHWHISPER." + ("ui" if ui == "gtk" else "qt_ui"), "--worker-python", python]
    if args.smoke_test:
        command += ["--smoke-test", str(Path(args.smoke_test).resolve())]
    return subprocess.call(command, cwd=ROOT.parent, env=env)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
