#!/bin/bash
# Every number check on the scenes named (default all), no pictures. Run it after the draft and before any fur.   ./check_all.sh [scene letters]
cd "$(dirname "$0")"; B="${BLENDER:-$(command -v blender || echo /Applications/Blender.app/Contents/MacOS/Blender)}"; mkdir -p work
S="${1:-$(python3 -c "import json; print(''.join(json.load(open('spans.json'))))")}"
run() { "$B" -b -t 3 --factory-startup --python "$@" > "work/$N.log" 2>&1; grep -E "Traceback|Error|line [0-9]+, in" "work/$N.log" | head -5; }
rm -f work/bones.json work/arms.json work/belts.json          # an old result must never be read as a new one
( N=touch run touch.py -- $S ) & ( N=bones run bones.py -- $S , work/bones.json ) & ( N=arms run arms.py -- $S 1 work/arms.json ) & wait
( N=belts run belts.py -- $S work/belts.json ) & ( N=holes run holes.py -- $S 2 ) & ( N=jump run jump.py -- $S ) & ( N=poke run poke.py -- $S 4 ) & wait
( N=cuffs run cuffs.py -- $S ) & wait
echo "== things inside other things";      grep -A40 "^TOUCH" work/touch.log
echo "== arm length and wrists";           python3 bones_sum.py work/bones.json
echo "== elbows";                          python3 arms_sum.py work/arms.json
echo "== dark holes at the cuffs";          grep -A20 "^CUFFS" work/cuffs.log | grep -v Blender
echo "== belt ends";                       python3 belts_sum.py work/belts.json work/belts_all.json
echo "== holes in the wound belt";         grep HOLE work/holes.log
echo "== belt ends jumping";               grep JUMP work/jump.log
echo "== pouches through sleeves";         grep POKE work/poke.log
