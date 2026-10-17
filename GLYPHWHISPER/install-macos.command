#!/usr/bin/env bash
set -euo pipefail
glyph_here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$glyph_here/install.sh" "$@"
