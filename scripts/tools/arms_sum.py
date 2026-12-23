# python3 arms_sum.py work/arms*.json
import sys, json
bad = 0; n = 0
for p in sys.argv[1:]:
    for k, v in json.load(open(p)).items():
        v = [(f, r) for f, r in v if r['seen']]
        if not v: continue
        n += 1; s = []
        for key, lim, sg in (('open', 70, -1), ('wrist', 40, 1), ('side', .6, -1), ('cam', .85, 1)):
            w = max(v, key=lambda x: sg * x[1][key]); c = sum(sg * r[key] > sg * lim for _, r in v)
            if c: s.append(f'{key} {w[1][key]} at f{w[0]} ({c}/{len(v)})')
        if s: bad += 1; print(f'{k:14s}', ' | '.join(s))
print(n, 'arms seen,', bad, 'to look at')
