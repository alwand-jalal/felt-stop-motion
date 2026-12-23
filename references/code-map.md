# Code map

`scripts/new_film.sh <folder>` puts all of this into one flat folder. Commands below run inside that folder.

**Contents:** 1 How a picture is made · 2 Files · 3 Axes and units · 4 Writing a scene · 5 Helper functions · 6 `pose` · 7 Extending · 8 Tools and how to call them · 9 The finished film as an example

---

## 1. How a picture is made

`make.py` → for each scene: `SCENE[letter]()` builds set and puppets once and returns `f(t)` → `handmade` studies the scene once, then for every second frame: chooses the moment (`clock`), calls `f(t)` → `q.pose(...)` places body, hands, clothes, belts → `clearfur` trims the wool → photograph → `hand_final/f####.png` and `plan_<scene>.json` → `join.py` holds each picture two frames, grades, adds the drum.

---

## 2. Files

| File | What it does |
|---|---|
| `squirrel.py` | the puppet: materials, fur, `Loft`, head, tail, clothes, `SHAPE`, `FUR`, `pose`, arms, sleeves, belts, trousers |
| `hands.py` | the hand model |
| `clearfur.py` | fur against cloth, every picture |
| `handmade.py` | the animator's hands: photographs on twos, small unevenness, heads, blinks, lamps |
| `film.py` | scene basics: camera, lights, mountains, stones, `blend`, `hold`, `CUTS` |
| `film2.py` | acting curves, hand helpers, sacks, light (`stage`), the wall scene |
| `shots2.py` | the 14 finished scenes, walks, sitting, swing, small props |
| `myshots.py` | **your scenes** (starter with three) |
| `current.py` | which scene file is used: `SHOTS=myshots` (standard) or `SHOTS=shots2` |
| `rifle.py`, `flag2.py`, `neon_assets.py` | props |
| `models.py`, `sheets.py`, `belt_sheet.py` | model sheets |
| `beats.json`, `beats_film.py`, `beatcheck.py` | beats |
| `make.py`, `join.py`, `smooth.py` | photograph, join, measure |
| `check_the_beat.html` | reference and film side by side |
| `test_hands.py`, `test_clearfur.py` | tests |

---

## 3. Axes and units

- **Puppet:** +x = its own LEFT, -y = forward (to the camera at yaw 0), +z = up. Ground z = 0. A normal one is about 1.76 high with turban.
- **Hand:** wrist at the origin, X along the knuckles, -Z to the fingertips, -Y palm.
- **Rifle:** +X to the muzzle.
- **Angles** in radians; `head=(nod, tip, look)`, `feet = (x, y, z, pitch, turn)`.
- **Time** in seconds; **frames** at 24 a second, only even ones; `SPAN` in frames.

---

## 4. Writing a scene

```python
def Xscene():
    """One sentence: who does what on which beat."""
    stage()                                   # light and landscape
    stones(12, [(-2.6, 1.5, .42)])            # set
    a = puppet('normal', 1.)                  # build once
    b1 = HEARD[8]                             # the beat it lands on

    def f(t):                                 # only smooth functions of t; no random, no state
        gm = shoulder(a, -.30, z=.44, tilt=.09)
        a.pose(loc=(0, 0, 0), yaw=.1, gun=gm, gun_ob=a.gun, rifle=True, grips=ONE,
               hands={'R': fist(gm), 'L': hang(a)}, fingers={'R': FIST, 'L': dict(shape='rest', other='flat', mix=.35)},
               head=(.03, 0, turn(t, b1, 0., .5)), blink=shut(t, b1 - .2), **alive(t))
    return f, []
```
Then letter in `SCENE`, camera in `CAMS`, frames in `SPAN` (all three must have the same letters). A scene that needs a calculation before (`laps`, poles) does it once outside `f`.

---

## 5. Helper functions

**Time:** `at(t, (time, value, speed), ...)`, `rise(t, h)`, `turn(t, h, a, b)`, `ease(a, b, t)`, `shut(t, *when)` blinks, `follow(z, t)`, `bp(t)` beat count, `sway`, `alive`.
**Hands:** `take(pos, fingers, palm)`, `fist(gm, at_)`, `FIST`, `ONE`, `LOW`, `hang(q)`, `laps(q, at_, **pose)`, `on_front(q, x, z, fingers)`, `front`, `F.blend(a, b, k, bulge)`, `F.hold`.
**Body:** `sit(q)`, `gait(q, b, travel, foot)`, `carry`, `swing`, `shoulder(q, x, z, tilt, size, back)`, `headmat`, `world`, `plus` (adds two head tuples).
**Set:** `stage(moss)`, `sacks`, `sack_wall`, `stones`, `stump`, `walnut`, `flag_at`, `map_marks`.

---

## 6. `pose`

`pose(loc, yaw, hip, lean, side, twist, head, head_off, hands, fingers, feet, knee_pole, elbow, blink, ears, tail, scarf, breath, gun, gun_ob, grips, rifle)`

- `hands={'L': matrix}`: a hand that is given beats a hand from `grips`. A hand that is neither hangs.
- `fingers={'L': dict(shape=..., other=..., mix=..., r=..., wiggle=...)}`.
- Through `handmade`, `q.pose` in a scene is the hand-moved version. `H.pose0(q, ...)` is the plain one: use it for measuring outside `f`.
- After it: `q.bones`, `q.short`, `q.arm_path`, `q.hand['L'].ob.matrix_basis`, `q.leg['L'].grid` (posed cloth).

---

## 7. Extending

| Want | Do |
|---|---|
| new character | `SHAPE` + `CAST` + `CASTN` (handmade) + `GAIT` + amp in `swing` |
| other animal | `characters-and-fur.md` section 9 |
| other clothes | `clothes.md` section 13, register in `clearfur.py` |
| new prop | a builder returning an empty; give it a clean round part to hold |
| new hold | `hands.md` sections 6 and 11 |
| other length, other song | `beats.json`, `SPAN`; `join.py` reads the length from the plans |
| upright film for phones | resolution in `film.py` and the size in `join.py`; move cameras back, fewer puppets side by side |

---

## 8. Tools and how to call them

Blender tools: `blender -b --factory-startup --python <tool>.py -- <arguments>`. Python tools: `venv/bin/python <tool>.py`. Every file explains itself in its first lines.

```bash
./draft.sh all        ./draft.sh AEI BDGK CF     # groups in parallel
./check_all.sh        ./check_all.sh AB
./stills.sh A:24 B:72
caffeinate -i ./final.sh
venv/bin/python numbered.py hand_still checks/main 24="On watch" 72="Sitting"
venv/bin/python look.py hand_still 700 700 3 24:.30,.30,.55,.62        # enlarged cut-out
venv/bin/python before_after.py old new out.png "Name:72:.05,.4,.4,.8"
venv/bin/python contact.py hand_final checks/all
venv/bin/python diff.py hand_final_v1 hand_final checks/diff.png
venv/bin/python strips.py work/bones.json hand_preview out.png normal:A:R:0,8,16,24
blender -b --factory-startup --python elbow_try.py -- A:24:normal:R          # ten elbow directions for one arm, measured
blender -b --factory-startup --python cuffs.py -- AB                          # dark holes at the wrists
BREAK=1 blender -b --factory-startup --python touch.py -- A                   # proof: must complain (cuffs.py too)
blender -b --factory-startup --python try.py -- A 24 .2,.6,.3,.9 checks/try
blender -b --factory-startup --python models.py -- cast faces turn        # or: -- one fat front
blender -b --factory-startup --python-exit-code 1 --python test_hands.py -- --check
venv/bin/python qa.py film.mp4 checks/qa hand_final                           # the finished file
venv/bin/python cad.py ours 24 film.mp4                                       # new pictures a second, holds, flicker
swift play.swift film.mp4
```

---

## 9. The finished film as an example

`SHOTS=shots2 blender -b --factory-startup --python make.py -- E preview` runs a scene of the squirrel film. Borrow whole scenes: C march with flag, D turban, E moustache, F guard, G tea and sugar, H and I cleaning a rifle, J feet, K asleep on watch, L flag, M salute, N map. Its beats are in `beats_film.py` / the original `beats.json`; with other beats the actions move along.
