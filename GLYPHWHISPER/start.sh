#!/usr/bin/env bash
set -euo pipefail
GLYPH_WHISPER_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec /usr/bin/python3 "$GLYPH_WHISPER_ROOT/launcher.py" "$@"
