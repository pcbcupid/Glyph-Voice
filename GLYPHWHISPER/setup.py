"""Private desktop environment, no Node, Android tools or system-wide installs."""
from pathlib import Path
import platform
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent


def install(skip_model=False, models_dir=None):
    supported = {("Windows", "amd64"), ("Linux", "x86_64"), ("Darwin", "x86_64"), ("Darwin", "arm64")}
    if (platform.system(), platform.machine().lower()) not in supported:
        raise ValueError("Installers target Windows x64, Linux x64, and Intel/Apple Silicon macOS. Other CPUs need compatible wheels; see README.")
    if platform.system() == "Darwin" and int(platform.mac_ver()[0].split(".")[0]) < 13:
        raise ValueError("This Qt desktop build needs macOS 13 or newer.")
    folder = ROOT / ".venv"
    python = folder / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if not folder.exists():
        venv.EnvBuilder(with_pip=True).create(folder)
    if not python.is_file():
        raise ValueError("Incomplete GLYPHWHISPER/.venv. Rename that folder and rerun; it was not deleted.")
    subprocess.run([str(python), "-m", "pip", "install", "--only-binary=:all:",
                    "-r", str(ROOT / "requirements-desktop.txt")], check=True)
    if not skip_model and not models_dir:
        from installation.setup import install_model
        install_model()  # Hash-verified and shared with web; never duplicated.
    subprocess.run([str(python), str(ROOT / "launcher.py"), "--ui", "qt", "--doctor"], check=True)
    print("\nGlyph Whisper installed. No firmware, web or Android environment changed.")
    print("Start: GLYPHWHISPER\\start.cmd" if sys.platform == "win32" else "Start: bash GLYPHWHISPER/start.sh")
    if models_dir:
        print("In Settings → Browse, choose the extracted Parakeet folder inside:", models_dir)
    elif skip_model:
        print("Model download skipped. Choose your extracted Parakeet folder in Settings.")
    if sys.platform.startswith("linux"):
        print("Linux Wayland auto-insert needs the GTK/clipboard portal packages; X11 uses Qt. See GLYPHWHISPER/README.md.")
