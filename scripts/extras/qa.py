"""Check the finished film and draw contact sheets.

Needs numpy (it does not start Blender):

    venv/bin/python qa.py <film.mp4> <out_dir> <picture folder>

Prints one PASS, WARN or FAIL line per check and exits with 1 if anything failed.
  FAIL  wrong file format or length, a pose not held for 2 frames, a repeated pose, a black, blown-out or blank frame
  WARN  look at it, may be intended: a cut between two similar pictures, a part that pops out and back (a quick grab does),
        one big step in a movement, light that changes, no sound (right for the silent version)
Writes sheet_shots.png (first, middle and last pose of every shot) and strip_<shot>.png (every pose of a shot;
flagged poses have a red frame, or yellow for a warning).
"""
import json
import os
import subprocess
import sys

import numpy as np

sys.dont_write_bytecode = True
FPS, HOLD, W, H = 24, 2, 1608, 1078
SHOTS, POSES, FRAMES, SECONDS = {}, 0, 0, 0.


def plan(folder):
    """Cuts and length from the plan_*.json files make.py leaves beside the pictures."""
    global SHOTS, POSES, FRAMES, SECONDS
    import glob
    p = sorted((json.load(open(x)), os.path.basename(x)[5:-5]) for x in glob.glob(folder + '/plan_*.json'))
    first = p[0][0][0]
    SHOTS = {n: (x[0] - first) // HOLD for x, n in p}
    POSES = (p[-1][0][-1] - first) // HOLD + 1
    FRAMES, SECONDS = POSES * HOLD, POSES * HOLD / FPS


def shot_of(k):
    return [n for n, s in SHOTS.items() if s <= k][-1]


# ---------------------------------------------------------------- limits (levels are 0..255)
SW, SH, BLOCK = 528, 354, 6     # the size the film is studied at, and the block averaged to hide the grain
HOLD_MEAN, HOLD_MAX = .5, 3.0   # the two frames of a pose may differ this much (whole picture, worst block) ...
HOLD_PART = .35                 # ... and the worst block by this part of a real pose change
SAME_POSE = .6                  # a repeat of the last pose: no 12 px area changed more than this (fresh grain alone gives about .4)
CUT_RATIO = 3.0                 # a cut is this many times the usual pose-to-pose change on both sides of it
Z_POP, Z_STEP = 7.0, 6.0        # robust z-scores for a pop and for a big step
POP_LEVELS, POP_BLOCKS = 6, 5   # a pop changes at least this many blocks by this many levels
POP_AREA = .03                  # a pop over more of the picture than this fails, a smaller one warns
LUMA_STEP = .015                # mean brightness step between poses, as part of the shot's brightness
BLACK, WHITE, BLOWN_AREA = 16, 250, .40

results = []


def say(verdict, what, detail=''):
    results.append(verdict)
    print(f'{verdict}  {what}' + (f': {detail}' if detail else ''), flush=True)


def check(ok, what, detail=''):
    say('PASS' if ok else 'FAIL', what, detail)


def some(items, n=10):
    return ', '.join(items[:n]) + (f' and {len(items) - n} more' if len(items) > n else '')


# ---------------------------------------------------------------- 1. the file
def moov_first(path):
    """Is the index in front of the pictures, so the film starts before it is fully loaded?"""
    with open(path, 'rb') as fh:
        end = fh.seek(0, 2)
        pos = 0
        while pos + 8 <= end:
            fh.seek(pos)
            head = fh.read(16)
            size, kind = int.from_bytes(head[:4], 'big'), head[4:8]
            if kind in (b'moov', b'mdat'):
                return kind == b'moov'
            size = int.from_bytes(head[8:16], 'big') if size == 1 else size
            if size < 8:
                break
            pos += size
    return False


def check_file(path, frames):
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path],
                       capture_output=True, text=True, check=True)
    info = json.loads(p.stdout)
    v = next((s for s in info['streams'] if s['codec_type'] == 'video'), {})
    a = next((s for s in info['streams'] if s['codec_type'] == 'audio'), None)
    check(frames == FRAMES, 'frame count', f'{frames} decoded, {FRAMES} wanted')
    check(v.get('r_frame_rate') == v.get('avg_frame_rate') == f'{FPS}/1', 'frame rate', f'{v.get("r_frame_rate")}, average {v.get("avg_frame_rate")}')
    check((v.get('width'), v.get('height')) == (W, H) and v.get('sample_aspect_ratio', '1:1') in ('1:1', '1617:1616'),
          'size', f'{v.get("width")}x{v.get("height")}, pixels {v.get("sample_aspect_ratio", "square")}')
    check(v.get('codec_name') == 'h264' and v.get('profile') == 'High' and v.get('pix_fmt') == 'yuv420p',
          'codec', f'{v.get("codec_name")} {v.get("profile")} level {v.get("level", 0) / 10}, {v.get("pix_fmt")}')
    tags = [v.get(k, 'missing') for k in ('color_primaries', 'color_transfer', 'color_space', 'color_range')]
    check(tags[0] == tags[2] == 'bt709' and tags[1] in ('bt709', 'iec61966-2-1') and tags[3] == 'tv', 'colour tags', '/'.join(tags))
    long = float(v.get('duration', 0))
    check(abs(long - SECONDS) < .002, 'video length', f'{long:.3f} s')
    if a is None:
        say('WARN', 'sound', 'none (right for the silent version, wrong for the one with a drum)')
    else:
        long = float(a.get('duration', 0))
        check(a.get('codec_name') == 'aac' and a.get('sample_rate') in ('44100', '48000') and a.get('channels') in (1, 2) and abs(long - SECONDS) < .05,
              'sound', f'{a.get("codec_name")}, {a.get("sample_rate")} Hz, {a.get("channels")} channels, {long:.3f} s, {int(a.get("bit_rate", 0)) // 1000} kb/s')
        p = subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-i', path, '-vn', '-af', 'volumedetect', '-f', 'null', '-'],
                           capture_output=True, text=True)
        peak = [ln.split(':')[-1].strip() for ln in p.stderr.splitlines() if 'max_volume' in ln]
        loud = float(peak[0].split()[0]) if peak else -99.
        if loud < -50 or loud > -.1:
            say('WARN', 'sound level', f'peak {loud:.1f} dB, ' + ('almost silent' if loud < -50 else 'may clip'))
        else:
            say('PASS', 'sound level', f'peak {loud:.1f} dB')
    check(moov_first(path), 'fast start', 'index at the front of the file')
    rate = float(info['format'].get('bit_rate', 0)) / 1e6
    say('PASS' if rate <= 25 else 'WARN', 'data rate', f'{rate:.1f} Mb/s, {os.path.getsize(path) / 1e6:.1f} MB')


# ---------------------------------------------------------------- 2. and 3. the pictures
def luma(rgb):
    return rgb @ np.array([.2126, .7152, .0722], np.float32)


def blocks(img):
    h, w = SH // BLOCK, SW // BLOCK
    return img[:h * BLOCK, :w * BLOCK].astype(np.float32).reshape(h, BLOCK, w, BLOCK, 3).mean((1, 3))


def decode(path):
    """Read every frame once. Keeps one small picture per pose, and per-frame numbers."""
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-nostdin', '-i', path, '-an', '-fps_mode', 'passthrough',
                          '-vf', f'scale={SW}:{SH}:flags=area+accurate_rnd+full_chroma_int:in_color_matrix=bt709:in_range=tv,format=rgb24',
                          '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    pics, blk, hold, odd, n, first = [], [], [], [], 0, None
    while True:
        raw = p.stdout.read(SW * SH * 3)
        if len(raw) < SW * SH * 3:
            break
        img = np.frombuffer(raw, np.uint8).reshape(SH, SW, 3)
        b = blocks(img)
        y = luma(img.astype(np.float32))
        why = ('black' if np.percentile(y, 99) < BLACK else
               'blown out' if (img.min(2) >= WHITE).mean() > BLOWN_AREA else
               'blank' if b.std((0, 1)).max() < 2 else None)
        if why:
            odd.append((n, why))
        if n % HOLD == 0:
            pics.append(img)
            blk.append(b)
            first = y
        else:
            hold.append((float(np.abs(y - first).mean()), float(np.abs(b - blk[-1]).max())))
        n += 1
    if p.wait():
        say('FAIL', 'decoding', 'ffmpeg reported an error')
    return n, pics, np.array(blk), np.array(hold).reshape(-1, 2), odd


def gain(b, a):
    """How much brighter the whole picture is in b than in a. The median ignores a moving subject or a local light."""
    b, a = luma(b), luma(a)
    ok = (a > 8) & (a < 245) & (b < 245)
    g = float(np.median(b[ok] / a[ok])) if ok.mean() > .1 else 1.
    return g if .8 < g < 1.25 else 1.                       # beyond that it is another picture, not a flicker


def robust_z(x, floor=.02):
    """Distance from the median in robust standard deviations. The floor stops a very even shot from flagging nothing much."""
    mid = np.median(x)
    return (x - mid) / max(1.4826 * np.median(np.abs(x - mid)), .12 * mid, floor)


def place(m):
    """Where in the picture a change is, in words a person can use."""
    y, x = np.unravel_index(m.argmax(), m.shape)
    return f'{("top", "middle", "bottom")[min(2, 3 * y // m.shape[0])]} {("left", "centre", "right")[min(2, 3 * x // m.shape[1])]}'


def name(k):
    return f'p{k:04d} ({shot_of(k)})'


def check_pictures(blk, hold, odd):
    """Returns {pose: 'FAIL' or 'WARN'} for the strips."""
    n, marks = len(blk), {}

    def mark(k, verdict):
        if marks.get(k) != 'FAIL':
            marks[k] = verdict

    delta = np.abs(np.diff(blk, axis=0)).max(3)             # worst channel of every block, pose k+1 against pose k
    peak = delta.max((1, 2))
    peak = np.minimum(np.r_[peak[:1], peak], np.r_[peak, peak[-1:]])        # the smaller change on either side of a pose
    loose = [k for k, (mean, worst) in enumerate(hold)
             if mean > HOLD_MEAN or worst > max(HOLD_MAX, HOLD_PART * peak[k])]
    for k in loose:
        mark(k, 'FAIL')
    check(not loose and len(hold) == n, 'every pose held for 2 frames',
          'not held: ' + some([f'{name(k)} frames {2 * k}-{2 * k + 1}' for k in loose]) if loose else
          f'{len(hold)} pairs, worst mean difference {hold[:, 0].max():.2f} levels' if len(hold) else 'no pairs')

    change = np.r_[0, delta.mean((1, 2))]                   # change[k]: from pose k-1 to pose k
    y = luma(blk)
    y = y[:, :y.shape[1] // 2 * 2, :y.shape[2] // 2 * 2]
    y = y.reshape(n, y.shape[1] // 2, 2, y.shape[2] // 2, 2).mean((2, 4))
    moves = np.abs(np.diff(y, axis=0)).max((1, 2))          # the most any 12 px area changed, grain averaged away
    stuck = [k for k in range(1, n) if moves[k - 1] < SAME_POSE]
    for k in stuck:
        mark(k, 'FAIL')
    check(not stuck, 'every pose changes', 'same picture as the pose before: ' + some([name(k) for k in stuck]) if stuck else
          f'smallest change is {moves.min():.1f} levels at {name(int(moves.argmin()) + 1)}')

    starts = [s for s in SHOTS.values() if s < n]
    ends = starts[1:] + [n]
    usual = {s: float(np.median(change[s + 1:e])) if e - s > 1 else 0. for s, e in zip(starts, ends)}
    late, moved = [], set()
    for before, s in zip(starts, starts[1:]):
        near = [k for k in range(max(1, s - 3), min(n, s + 4)) if k == s or k not in starts]
        top = max(near, key=lambda k: change[k])
        if top != s or change[s] < CUT_RATIO * max(usual[before], usual[s], .3):
            late.append(f'{shot_of(s)} should start at p{s:04d}, ' +
                        (f'the picture changes at p{top:04d}' if top != s else 'no clear cut there'))
            mark(s, 'WARN')
            moved.add(top)
    say('PASS' if not late and len(starts) == len(SHOTS) else 'WARN', 'cuts on the shot starts',
          some(late) + '   (two similar pictures can hide a cut: look)' if late else f'{len(starts) - 1} of {len(SHOTS) - 1} cuts at the right pose')

    pops, small, steps, flicker, local = [], [], [], [], []
    for s, e in zip(starts, ends):
        if e - s < 4:
            continue
        g = np.ones(n)
        g[s + 1:e] = [gain(blk[k], blk[k - 1]) for k in range(s + 1, e)]
        # A pop: the pose differs from both neighbours where the neighbours agree with each other, by more than
        # that part of the picture usually changes (the turning point of a normal movement stays below that).
        normal = np.median(delta[s:e - 1], axis=0)
        maps = {}
        for k in range(s + 1, e - 1):
            a, b, c = blk[k - 1], blk[k] / g[k], blk[k + 1] / (g[k] * g[k + 1])
            maps[k] = np.clip(np.minimum(np.abs(b - a), np.abs(b - c)) - np.abs(c - a), 0, None).max(2)
            maps[k] = np.clip(maps[k] - normal, 0, None)
        ks = np.array(list(maps))
        count = np.array([(maps[k] > POP_LEVELS).sum() for k in ks])
        zs = np.maximum(robust_z(np.array([maps[k].mean() for k in ks])), robust_z(count, 1))
        here = moved | {k + 1 for k in moved}               # a misplaced cut is reported once, not again as a pop or a step
        for k, z, size in sorted(zip(ks.tolist(), zs, count), key=lambda t: -t[2]):
            area = size / maps[k].size
            if z > Z_POP and size >= POP_BLOCKS and not here & {k, k + 1}:
                here |= {k, k + 1}
                (pops if area > POP_AREA else small).append(f'{name(k)} {place(maps[k])}, {100 * area:.1f}% of the picture, z {z:.0f}')
                mark(k, 'WARN')
        ks = np.arange(s + 1, e)
        even = np.array([np.abs(blk[k] / g[k] - blk[k - 1]).max(2).mean() for k in ks])
        real = np.array([k not in stuck for k in ks])       # repeated poses would drag the usual change down
        mid = np.median(even[real]) if real.any() else 0
        for k, z, size in zip(ks[real], robust_z(even[real]) if real.any() else (), even[real]):
            if z > Z_STEP and size > 2 * mid and size > .5 and k not in here:
                steps.append(f'{name(k)} {size / max(mid, .01):.1f}x the usual change, z {z:.0f}')
                mark(k, 'WARN')
        mean = luma(blk[s:e]).mean((1, 2))
        for k in ks:
            step = (mean[k - s] - mean[k - s - 1]) / max(np.median(mean), 1)
            if abs(step) <= LUMA_STEP or k in here:
                continue
            whole = abs(g[k] - 1) > LUMA_STEP / 2 and (g[k] > 1) == (step > 0)
            (flicker if whole else local).append(f'{name(k)} {100 * step:+.1f}%')
            mark(k, 'WARN')
    say('WARN' if pops else 'PASS', 'pops', some(pops) + '   look at these: a quick grab or a falling lump is right, a part that jumps out and back is not' if pops else 'none')
    if small:
        say('WARN', 'small pops', some(small))
    if steps:
        say('WARN', 'big steps', some(steps))
    say('WARN' if flicker else 'PASS', 'brightness flicker', some(flicker) + '   (the lamps wander up to 1.6% on purpose)' if flicker else 'none')
    if local:
        say('WARN', 'light changes in part of the picture', some(local))
    for f, _ in odd:
        mark(f // HOLD, 'FAIL')
    check(not odd, 'no black, blown-out or blank frames', some([f'frame {f}, {name(f // HOLD)} {why}' for f, why in odd]))
    return marks


# ---------------------------------------------------------------- 4. contact sheets
FONT = dict(zip('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-.:', (bytes.fromhex(x) for x in '''
3E5149453E 00427F4000 4261514946 2141454B31 1814127F10 2745454539 3C4A494930 0171090503 3649494936 064949291E
7E1111117E 7F49494936 3E41414122 7F4141221C 7F49494941 7F09090901 3E4149497A 7F0808087F 00417F4100 2040413F01
7F08142241 7F40404040 7F020C027F 7F0408107F 3E4141413E 7F09090906 3E4151215E 7F09192946 4649494931 01017F0101
3F4040403F 1F2040201F 3F4038403F 6314081463 0708700807 6151494543 0808080808 0060600000 0036360000'''.split())))
INK, PAPER, RED, YELLOW = (235, 235, 235), (24, 24, 26), (235, 40, 40), (240, 200, 40)


def write(img, x, y, text, size=2, ink=INK, box=None):
    """Draw text with a 5x7 dot font (this ffmpeg has no drawtext)."""
    if box:
        img[max(0, y - size * 2):y + 9 * size, max(0, x - size * 2):x + (6 * len(text) + 1) * size] = box
    for i, ch in enumerate(text.upper()):
        if ch in FONT:
            dots = np.array([[c >> r & 1 for c in FONT[ch]] for r in range(7)], bool)
            dots = dots.repeat(size, 0).repeat(size, 1)
            x0 = x + 6 * size * i
            img[y:y + 7 * size, x0:x0 + 5 * size][dots] = ink


def save_png(img, path):
    h, w = img.shape[:2]
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-i', '-', '-frames:v', '1', path],
                   input=img.tobytes(), check=True)


def half(img):
    return img.reshape(SH // 2, 2, SW // 2, 2, 3).mean((1, 3)).round().astype(np.uint8)


def put(sheet, x, y, img, label, verdict=None, size=2):
    h, w = img.shape[:2]
    sheet[y:y + h, x:x + w] = img
    write(sheet, x + 3 * size, y + 3 * size, label, size, box=PAPER)
    if verdict:
        c = RED if verdict == 'FAIL' else YELLOW
        t = 4
        sheet[y:y + t, x:x + w] = sheet[y + h - t:y + h, x:x + w] = c
        sheet[y:y + h, x:x + t] = sheet[y:y + h, x + w - t:x + w] = c


def sheets(pics, marks, out):
    n, tw, th, gap, bar = len(pics), SW // 2, SH // 2, 4, 26
    names = [s for s in SHOTS if SHOTS[s] < n]
    span = {s: (SHOTS[s], SHOTS[t] if t else n) for s, t in zip(names, names[1:] + [None])}
    row = bar + th + 8
    col = 3 * (tw + gap) + 12
    sheet = np.full((8 + row * ((len(names) + 1) // 2), 2 * col - 4, 3), PAPER, np.uint8)
    for i, s in enumerate(names):
        a, b = span[s]
        x, y = 4 + col * (i % 2), 8 + row * (i // 2)
        write(sheet, x + 2, y + 4, f'Shot {s}  p{a:04d}-p{b - 1:04d}  {a / 12:.2f}-{b / 12:.2f} s')
        for j, k in enumerate((a, (a + b - 1) // 2, b - 1)):
            put(sheet, x + j * (tw + gap), y + bar, half(pics[k]), f'p{k:04d}', marks.get(k))
    save_png(sheet, os.path.join(out, 'sheet_shots.png'))
    for s in names:
        a, b = span[s]
        big = b - a <= 9
        cols, w, h = (3, SW, SH) if big else (6, tw, th)
        sheet = np.full((bar + 8 + -(-(b - a) // cols) * (h + gap), cols * (w + gap) + 4, 3), PAPER, np.uint8)
        write(sheet, 6, 8, f'Shot {s}  p{a:04d}-p{b - 1:04d}  {b - a} poses  {a / 12:.2f}-{b / 12:.2f} s')
        for i, k in enumerate(range(a, b)):
            put(sheet, 4 + i % cols * (w + gap), bar + 4 + i // cols * (h + gap), pics[k] if big else half(pics[k]), f'p{k:04d}', marks.get(k))
        save_png(sheet, os.path.join(out, f'strip_{s}.png'))
    return len(names) + 1


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    film, out, pictures = sys.argv[1:]
    plan(pictures)
    if not os.path.isfile(film):
        sys.exit(f'qa: no such film: {film}')
    os.makedirs(out, exist_ok=True)
    n, pics, blk, hold, odd = decode(film)
    check_file(film, n)
    if len(pics) > 1:
        if len(pics) > POSES:
            pics, blk, hold = pics[:POSES], blk[:POSES], hold[:POSES]
        marks = check_pictures(blk, hold, odd)
        print(f'      {sheets(pics, marks, out)} contact sheets in {os.path.abspath(out)}')
    bad, look = results.count('FAIL'), results.count('WARN')
    print(f'{"FAILED" if bad else "OK"}: {results.count("PASS")} passed, {bad} failed, {look} to look at')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
