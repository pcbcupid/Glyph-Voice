"""Use Fedora GTK for the shell, a private Python environment for speech."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def worker_python():
    required = dict(line.split("==") for line in (ROOT / "requirements.txt").read_text().splitlines() if line)
    check = "from importlib.metadata import version; assert all(version(k)==v for k,v in " + repr(required) + ".items())"
    override = os.environ.get("GLYPHWHISPER_PYTHON") or os.environ.get("VOICING_AI_PYTHON")
    candidates = ([Path(override)] if override else []) + [
        ROOT / ".venv/bin/python", ROOT.parent / ".tools/local-stt-venv/bin/python",
        ROOT.parent / ".tools/web-venv/bin/python", ROOT.parent / ".venv/bin/python"]
    for python in candidates:
        if python.is_file():
            try:
                if subprocess.run([str(python), "-c", check], capture_output=True, timeout=10).returncode == 0:
                    return str(python)
            except (OSError, subprocess.TimeoutExpired):
                pass
    raise ValueError("Speech dependencies are missing. Run: bash GLYPHWHISPER/install.sh")


def main():
    parser = argparse.ArgumentParser(description="Glyph Whisper · Fedora desktop prompt dictation")
    parser.add_argument("--doctor", action="store_true", help="Check dependencies without opening a window or connecting to anything")
    parser.add_argument("--smoke-test", metavar="PNG", help="Render our own overlay to PNG; no input/network activity")
    args = parser.parse_args()
    gtk_python = "/usr/bin/python3"
    check = "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk, GdkX11"
    if subprocess.run([gtk_python, "-c", check], capture_output=True).returncode:
        raise ValueError("Fedora GTK bindings missing. Install: sudo dnf install python3-gobject gtk3 xorg-x11-server-Xwayland xdg-desktop-portal-gnome")
    python = worker_python()
    if args.doctor:
        print("GTK 3: available\nSpeech runtime: " + python)
        print("Desktop: " + os.environ.get("XDG_CURRENT_DESKTOP", "unknown"))
        print("Session: " + os.environ.get("XDG_SESSION_TYPE", "unknown"))
        print("Display: " + ("available" if os.environ.get("DISPLAY") else "missing"))
        sys.path.insert(0, str(ROOT.parent))
        from GLYPHWHISPER.storage import discover_model
        print("Parakeet folder: " + (discover_model() or "choose it in Settings"))
        print("No model loaded, no board connection, no desktop permission requested.")
        return 0
    # GNOME Wayland does not let arbitrary native Wayland windows choose their
    # position. XWayland supplies the non-focusing bottom overlay. Input goes via
    # the portal, so native Wayland target applications are supported as well.
    env = dict(os.environ, GDK_BACKEND="x11")
    command = [gtk_python, "-m", "GLYPHWHISPER.ui", "--worker-python", python]
    if args.smoke_test:
        command += ["--smoke-test", str(Path(args.smoke_test).resolve())]
    os.chdir(ROOT.parent)
    os.execve(gtk_python, command, env)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
