#!/usr/bin/env bash
set -euo pipefail
GLYPH_WHISPER_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
for glyph_python in "$GLYPH_WHISPER_ROOT/.venv/bin/python" "$GLYPH_WHISPER_ROOT/../.tools/local-stt-venv/bin/python" python3; do
    if command -v "$glyph_python" >/dev/null 2>&1; then
        exec "$glyph_python" "$GLYPH_WHISPER_ROOT/launcher.py" "$@"
    fi
done
printf '%s\n' 'Python is missing. Run: bash GLYPHWHISPER/install.sh' >&2
exit 1
