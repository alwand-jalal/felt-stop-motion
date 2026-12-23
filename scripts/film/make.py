"""Photographs the film, one picture every two frames (12 pictures a second).

blender -b --factory-startup --python make.py -- <scene letters | all> <preview|still|final> [first-last | f1,f2,...]   (24 fps frame numbers)

preview  no hair, .1 to .5 s a picture: movement, hands, elbows, props      -> hand_preview/
still    full fur at half size: the main pictures for approval              -> hand_still/
final    full fur at SC (.75) and SPP (18); finished pictures are skipped   -> hand_final/
BARE=1 no fur with real light · SHADOW=1 shadows in the preview · SHOTS=shots2 the finished squirrel film
"""
import bpy, sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film2 as K
from current import Q
import film as F, squirrel as S
import handmade as H

args = sys.argv[sys.argv.index('--') + 1:]
names, mode = args[0], args[1]
if names == 'all':
    names = ''.join(Q.SCENE)
json.dump(Q.SPAN, open(os.path.join(K.HERE, 'spans.json'), 'w'))                 # the shell scripts read which frames belong to which scene
if mode == 'preview' or os.environ.get('BARE'):
    S.fur = lambda ob, *a, **k: S.empty(ob.name + '_nofur', ob)
    S.Loft.fuzz = S.Loft.fuzz_update = lambda *a, **k: None
out = os.path.join(K.HERE, 'hand_' + mode)
os.makedirs(out, exist_ok=True)
COL = (('skin', (.75, .16, .05)), ('ear', (.8, .4, .35)), ('eye', (.01,) * 3), ('wood', (.25, .12, .05)), ('metal', (.35, .36, .38)), ('band', (.7,) * 3), ('burlap', (.62, .46, .26)), ('twine', (.25, .1, .05)),
       ('ground', (.25, .28, .12)), ('scarf', (.8, .78, .7)), ('coat', (.42, .40, .18)), ('sash', (.6, .15, .12)), ('backdrop', (.2, .21, .23)), ('ridge', (.15, .15, .16)), ('mist', (.2, .2, .22)),
       ('walnut', (.35, .18, .07)), ('sugar', (1, 1, 1)), ('teaglass', (.6, .8, .8)), ('tea', (.5, .12, .02)), ('rockm', (.3, .28, .25)), ('ink', (.1, .05, .03)), ('map', (.75, .62, .38)))


def wait_for_power(low=20):
    """Never drain the laptop: on battery at 20% or less, pause until the charger is in. Finished pictures stay."""
    import re, subprocess
    told = False
    while True:
        b = subprocess.run(['pmset', '-g', 'batt'], capture_output=True, text=True).stdout
        m = re.search(r'(\d+)%', b)
        if 'AC Power' in b or not m or int(m.group(1)) > low:
            if told:
                print('POWER is back, going on', flush=True)
            return
        if not told:
            print('POWER low (%s%%), waiting for the charger' % m.group(1), flush=True)
            told = True
        time.sleep(30)


H.install()
for nm in names:
    t0 = time.time()
    H.held.clear(), H.wool.clear(), H.lamps.clear(), H.people.clear()
    F.reset()
    sc = F.sc
    f, quick = Q.SCENE[nm]()
    F.camera(**Q.CAMS[nm])
    p0, p1 = Q.SPAN[nm]
    H.now['t0'] = p0 / 24
    H.study(f, p0 / 24, p1 / 24)
    todo = list(range(p0, p1, 2))                    # one photograph every two frames, like the reel
    if mode == 'preview':
        sc.render.engine = 'BLENDER_WORKBENCH'
        sh = sc.display.shading
        sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = 'STUDIO', 'MATERIAL', bool(os.environ.get('SHADOW')), False
        sc.display.render_aa = 'FXAA'
        for o in bpy.data.objects:                  # plain cloth is enough to judge movement
            for md in o.modifiers:
                if md.type == 'SUBSURF':
                    md.levels = md.render_levels = 0
        for m in bpy.data.materials:
            k = m.name.lower()
            for tag, c in COL:
                if tag in k:
                    m.diffuse_color = (*c, 1)
    scale, spp = dict(preview=(.4, 1), still=(.5, 18), final=(float(os.environ.get('SC', .75)), int(os.environ.get('SPP', 18))))[mode]
    sc.cycles.adaptive_threshold = .03
    sc.render.resolution_x, sc.render.resolution_y = 1608, 1078
    sc.render.resolution_percentage = int(scale * 100)
    sc.cycles.samples = spp
    json.dump(todo, open(os.path.join(out, f'plan_{nm}.json'), 'w'))
    if len(args) > 2:
        want = [int(x) for x in args[2].split(',')] if '-' not in args[2] else range(*map(int, args[2].split('-')))
        todo = [x for x in (want if '-' not in args[2] else todo) if x in want and p0 <= x < p1]
        odd = [x for x in todo if (x - p0) % 2]
        if odd:
            sys.exit(f'pictures are taken on every second frame from {p0}: no picture at {odd}')
    print('SHOT', nm, 'built in %.1fs, %d pictures' % (time.time() - t0, len(todo)), flush=True)
    for fr in range(p0, p1, 2):
        path = os.path.join(out, f'f{fr:04d}.png')
        if fr not in todo or (mode == 'final' and os.path.exists(path)):
            H.photograph(f, fr, dry=True)            # nobody photographs it again, but the puppets were moved
            continue
        if mode == 'final':
            wait_for_power()
        t1 = time.time()
        H.photograph(f, fr)
        sc.frame_set(fr + 1)
        sc.cycles.seed = 7
        tmp = path[:-4] + '_part.png'
        sc.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        os.replace(tmp, path)
        print('PIC', nm, fr, '%.1fs' % (time.time() - t1), flush=True)
