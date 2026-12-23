#!/bin/bash
# Main pictures with full fur, one scene after another (only ONE of these at a time: two share the graphics chip and both crawl).
#   ./stills.sh A:8,40 B:84 C:104,128        stops by itself at 20% battery
cd "$(dirname "$0")"; B="${BLENDER:-$(command -v blender || echo /Applications/Blender.app/Contents/MacOS/Blender)}"; mkdir -p work
while pgrep -f "make.py -- [A-Za-z]* (still|final)" >/dev/null; do sleep 2; done
for x in "$@"; do
  if command -v pmset >/dev/null; then b=$(pmset -g batt | grep -o '[0-9]*%' | head -1 | tr -d %); if pmset -g batt | grep -q "Battery Power" && [ "${b:-100}" -le 20 ]; then echo "STOPPED at $b% before $x"; exit; fi; fi
  s=${x%%:*}; f=${x#*:}
  "$B" -b --factory-startup --python make.py -- "$s" still "$f" 2>&1 | tee "work/still_$s.log" | grep --line-buffered -E "PIC|POWER|Error|second frame|line [0-9]+, in"
done; echo ALL DONE
