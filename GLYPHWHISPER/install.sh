#!/usr/bin/env bash
set -euo pipefail
GLYPH_WHISPER_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# Reuse the verified Python bootstrap, not the Node/web installer.
exec bash "$GLYPH_WHISPER_ROOT/../installation/bootstrap.sh" --glyph-whisper "$@"
