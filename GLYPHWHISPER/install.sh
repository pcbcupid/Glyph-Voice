#!/usr/bin/env bash
# Fedora-first. Never changes the original Android/web environments or firmware.
set -euo pipefail
GLYPH_WHISPER_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if ! /usr/bin/python3 -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk, GdkX11' 2>/dev/null; then
    printf '%s\n' 'Install Fedora desktop dependencies first:' 'sudo dnf install python3-gobject gtk3 xorg-x11-server-Xwayland xdg-desktop-portal-gnome'
    exit 1
fi
if /usr/bin/python3 "$GLYPH_WHISPER_ROOT/launcher.py" --doctor; then
    printf '%s\n' 'Existing speech runtime can be reused without modifying it. Ready.'
else
    /usr/bin/python3 -m venv "$GLYPH_WHISPER_ROOT/.venv"
    "$GLYPH_WHISPER_ROOT/.venv/bin/python" -m pip install --only-binary=:all: -r "$GLYPH_WHISPER_ROOT/requirements.txt"
    /usr/bin/python3 "$GLYPH_WHISPER_ROOT/launcher.py" --doctor
fi
printf '%s\n' 'Start with: bash GLYPHWHISPER/start.sh' 'Use your existing Parakeet folder. No model or firmware is duplicated.'
