#!/bin/bash
# Hairless draft of the scenes, one Blender for each group, all at the same time (three groups is right for 16 GB).
#   ./draft.sh all            ./draft.sh AEI BDGK CFHJLMN
cd "$(dirname "$0")"; B="${BLENDER:-$(command -v blender || echo /Applications/Blender.app/Contents/MacOS/Blender)}"; mkdir -p work
for g in "${@:-all}"; do "$B" -b --factory-startup --python make.py -- "$g" preview > "work/draft_$g.log" 2>&1 & done
wait
grep -h -A8 "Traceback" work/draft_*.log | head -30
ls hand_preview/f*.png 2>/dev/null | wc -l
