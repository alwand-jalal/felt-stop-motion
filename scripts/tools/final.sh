#!/bin/bash
# The whole film with fur. One Blender for each scene (memory is given back in between). Finished pictures are kept: run it again to carry on.
#   caffeinate -i ./final.sh            all scenes          caffeinate -i ./final.sh C D       only these
# Do not edit any .py here, or this file, while it runs. Before a remake move the old pictures away: mv hand_final hand_final_v1
cd "$(dirname "$0")"; B="${BLENDER:-$(command -v blender || echo /Applications/Blender.app/Contents/MacOS/Blender)}"; mkdir -p work
[ -f spans.json ] || { echo "make a draft first (./draft.sh all), it writes spans.json"; exit 1; }
missing() { python3 - "$1" <<'P'
import json, os, sys
a, b = json.load(open('spans.json'))[sys.argv[1]]; sys.exit(0 if any(not os.path.exists('hand_final/f%04d.png' % f) for f in range(a, b, 2)) else 1)
P
}
L="${*:-$(python3 -c "import json; print(*json.load(open('spans.json')))")}"
for try in 1 2; do for s in $L; do
  missing "$s" && "$B" -b --factory-startup --python make.py -- "$s" final 2>&1 | grep --line-buffered -E "SHOT|PIC|POWER|Error|line [0-9]+, in" >> work/final.log
done; done
python3 -c "
import os, json; m=[k for a,b in json.load(open('spans.json')).values() for k in range(a,b,2) if not os.path.exists('hand_final/f%04d.png'%k)]; print('missing pictures:',len(m),m[:20])"
