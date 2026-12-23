#!/bin/bash
# Start a new film: copies the working code and the checking tools into one folder.
#   new_film.sh <new folder>
# After it: put the song's beats in beats.json, write the scenes in myshots.py, and work inside that folder.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; D="$1"
[ -n "$D" ] || { echo "usage: new_film.sh <new folder>"; exit 1; }
[ -e "$D/make.py" ] && { echo "There is a film in $D already; nothing was changed."; exit 1; }
mkdir -p "$D/work" "$D/ref" "$D/checks"
cp "$HERE"/film/* "$D/"; cp "$HERE"/tools/* "$D/"; cp "$HERE"/extras/* "$D/"
chmod +x "$D"/*.sh
B=""; for x in "$BLENDER" "$(command -v blender || true)" /Applications/Blender.app/Contents/MacOS/Blender; do [ -n "$x" ] && [ -x "$x" ] && { B="$x"; break; }; done
echo "film folder : $D"
echo "blender     : ${B:-NOT FOUND (install Blender 5.x, or set BLENDER=/path/to/blender)}"
echo "ffmpeg      : $(command -v ffmpeg || echo 'NOT FOUND')"
P="$D/venv/bin/python"
[ -x "$P" ] || python3 -m venv --system-site-packages "$D/venv"
"$P" -c 'import PIL, numpy' 2>/dev/null || "$P" -m pip -q install --retries 0 --timeout 10 pillow numpy 2>/dev/null || echo "NOTE        : Pillow could not be fetched (no internet?). Blender work runs without it; for the picture tools do this later: \"$P\" -m pip install pillow numpy"
echo "python      : $P   (Pillow and numpy, for the picture tools)"
echo "try it      : cd \"$D\" && ./draft.sh all"
