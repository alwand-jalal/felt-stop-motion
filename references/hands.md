# Hands, wrists, elbows and arms

This was the hardest part of the first film. The hands were rejected **six times**; hands and elbows have to be perfect. Read all of this before posing a single hand. Nearly every mistake below looked fine in the numbers and in small pictures, and was obvious to the person at first sight.

**Contents**
1. The short version (12 rules)
2. What a felt hand looks like: measured proportions
3. How the hand model works (`hands.py`)
4. Left and right: never mirror a thumb
5. How the arm works (`squirrel.py`)
6. Posing recipe: prop first, hand second, elbow third
7. The holds that work, one by one, with numbers
8. Every mistake that was made, its cause and its fix
9. How a hand moves in stop-motion
10. How to check hands (order matters)
11. New animals, new props, new holds

---

## 1. The short version

1. **One arm length, always.** Upper arm = forearm = `.33 x B['arm']`. If the hand cannot reach, move the prop or lean the body. Never lengthen the arm. Stretching was the root cause of half of all complaints.
2. **The wrist is almost straight.** Aim for under 30 degrees, never over 42. A bent wrist reads as broken or twisted.
3. **The elbow is round, close to the ribs, at the side or a little behind.** Never in front of the chest, never pointed, never winging out sideways.
4. **You must be able to follow the arm** from shoulder to elbow to hand in the picture. If the elbow is hidden inside or in front of the body, the forearm seems to come out of the chest.
5. **Simplest hold wins: rifle low in ONE hand, the other arm hangs.** This one change removed about 70 % of all arm faults. Use two hands only when the story needs it.
6. **A belly is in the way.** A fat puppet cannot reach across himself. Bring the prop to his side, use one hand, or rest the hand on his sash.
7. **Prop first, then the hand from the prop.** The hand is set by where it touches (`take`, `fist`, `contact`), never by where the wrist happens to be.
8. **Grip radius = the real thickness of the thing** in the puppet's own scale, or the fingers float or sink.
9. **Fingers go round the front, thumb goes behind (or on top).** The back of the hand usually faces the camera. A palm shown to the camera is nearly always wrong.
10. **Resting hands lie on the real cloth**, sampled from the posed mesh (`laps`, `on_front`), not at guessed coordinates.
11. **Look at every hand 4 times enlarged, with fur, and also between the main pictures.** Small sheets hide everything.
12. **A clean check proves nothing until the check has caught the old mistake.** See section 10.

---

## 2. What a felt hand looks like

Measured on the real felt puppets of the reference film (pixels, several puppets), next to what we had wrong first:

| Measure | Real puppets | Our first hands | What to build |
|---|---|---|---|
| Hand length / head height | .71 to .82 (.55 to .66 of head WIDTH) | .47 to .50 (too small) | .70 to .78 |
| Knuckle width / head width | .33 to .39 | far thinner | palm about 136 mm x `SIZE` |
| Finger length / palm length | .82 to 1.15 visible, blunt stubs | 1.37, with claws 1.52, looked like 1.6 to 1.9 | reach 198 mm (was 223) |
| One finger's thickness | 21 to 24 % of the palm width | thin sticks | radius 15 mm at the root to 9.6 at the tip |
| Four fingers together | fill 88 to 95 % of the knuckles | a comb with gaps of 75 to 85 % | gaps 0 to 20 % of a finger at the roots |
| Spread | 6 to 12 degrees at rest and on paper, 25 to 35 for a wave | too even | the `fan` numbers in `POSE` |
| Relative lengths | third 1.00, fourth .93 to .96, second .80 to .84, fifth .72 to .78, thumb .52 to .58 | all alike | bones in `LENGTH` |
| Inner cuff / wrist | 1.24 to 1.42 | 2.0 to 2.09, a "black bullseye" hole | shirt rings roll inward to radius .029 |
| Coat cuff / hand | 1.40 to 1.75 | 1.9 with piping | radius .0675 at the turned cuff |

What makes it read as felt and not as plastic, sausage or stick:
- **Four separate, blunt, soft fingers and a thumb**, each bending 5 to 12 degrees differently from its neighbour. Identical fingers look like a rake.
- **Short fuzz on the hand.** Long arm fur on the hand hid the fingers and made the wrist as wide as the palm: a "furry stick". Back-of-hand hairs are `.0040` at the fingers growing to `.019` at the sleeve; finger fuzz is `.0038`.
- **A narrow wrist** that disappears into a snug inner cuff. The forearm must fill the sleeve.
- **Dark shading between the fingers** (`1 - .43 |cos|^2`), otherwise orange wool on orange wool becomes one lump at film size.
- **The hand a shade darker and redder than the arm** (`F['top'] * .86`), so it stands out from a pale sleeve. Grey puppets stay grey.
- **Tiny blunt claws** (radius 2.7 mm). Long dark claws looked spidery and poked through paper and out of fists.
- A palm with soft pads (five) and a flattened section at the knuckles that rolls into a round forearm.

`assets/examples/hand_shapes.jpg` shows every shape from the back, palm and side (left of each pair = older model, right = current).

---

## 3. How the hand model works (`scripts/film/hands.py`)

Hand space: the wrist is the origin. **X = along the row of knuckles, -Z = toward the fingertips, -Y = the palm side.** Units inside the solver are millimetres; `SIZE = 1.22` scales the finished hand ("big soft paws").

- `AXIS = (-30, 92)`: where the middle of a held bar lies (30 mm in front of the palm, 92 mm from the wrist).
- `ROOT` = knuckle positions, `LENGTH` = three bones for each finger. **Bone lengths never change**, whatever the pose: an earlier version morphed between shapes point by point and the fingers grew and shrank while closing.
- Shapes: `rest hang grip hook pinch twirl cup point flat spread paper trigger`.

| Shape | Use it for |
|---|---|
| `rest` | lying on something, hanging loose. The default |
| `hang` | hanging free, a little straighter |
| `grip` | anything round: rifle, pole, rod. Give `r` |
| `hook` | carrying a strap or a handle from below |
| `pinch` | sugar lump, hat brim, collar, small things between thumb and two fingers |
| `twirl` | a moustache tip, a thread |
| `cup` | a nut, a ball, a bowl from the side. Give `r` |
| `point` | pointing |
| `flat` | under a saucer, on a heart, on a table |
| `spread` | a wave, surprise, falling |
| `paper` | four fingers behind a sheet, thumb in front |
| `trigger` | a grip with the index a little higher. **Avoid it**: at the first -40 degrees it was a spike. Use `grip` |

- Mix two shapes: `dict(shape='rest', other='flat', mix=.35)`. A relaxed hanging hand is exactly that. `wiggle` gives five small finger offsets (clipped to .12).
- For `grip`, `hook`, `cup` the solver bends each link until its pad lies ON a cylinder of radius `r` (pads clear nine bar sizes from 12 to 50 mm by thousandths of a millimetre).
- `contact(shape, r=...)` returns the **touch point** in hand space: finger pads for open hands, the bar's middle for grips, the point between thumb and finger for a pinch. All placing goes through this point, already multiplied by `SIZE`. Change `SIZE` in one place only; when the model was enlarged but the touch point was not, every hand floated.

---

## 4. Left and right: never mirror a thumb

The first hands had thumbs on the wrong side in several scenes. People see it at once, even when they cannot say what is wrong.

- LEFT hand: thumb at local **+X**. RIGHT hand: thumb at local **-X**. In both, `palm = fingers x row` and `row = palm x fingers`.
- Do not write hand matrices by feel. Say what the hand does and let the thumb follow:

```python
take(pos, fingers, palm)            # where it touches, where the fingers point, where the palm looks
F.hold(I3, I4, pos, fingers, row)   # the same with the knuckle row given: only when you must control the row
```

- Test for a fist round an upright bar: **the thumb is up** (toward the muzzle) and lies behind the wood. If the thumb points down you have a mirrored fist: flip the row (`-bar` instead of `bar`).
- A hand on the thigh: thumb toward the other leg. A hanging hand: palm to the leg, thumb forward. A palm-up cradle: fingers in front, thumb behind.
- Look at your own hand doing it, in words, before writing the numbers: "right hand, wood lies in the palm, thumb on the body side, knuckles down". It is faster than three renders.

---

## 5. How the arm works (`squirrel.py`)

- `L_ARM = L_FORE = .33 * B['arm']`. Comfortable reach is up to `.60` from shoulder to wrist (`.66` is a dead straight arm). `q.short['L']` says by how much a hand fell short. More than `.012` = move something.
- `reach()` finds elbow and wrist. `swing()` turns the hand **about its touch point** (about the bar for a grip, up to 1.75 rad; paper .70; others 1.05) until the wrist bend is under `WRIST = 42 degrees`. So the grip stays on the rifle while the wrist straightens itself. If a pose needs a lot of this, the pose is wrong: change the elbow or the prop.
- The shoulder sits at .80 of the torso height.
- **Elbow direction** ("pole"): default `V(s*.75, .45, -.75)` = out to its own side, a little back, down. `s` is +1 for left, -1 for right. When a hand crosses the chest the rule blends to `V(s*1.05, -1.0, -.72)` (`VP`), so the elbow stays on its own side instead of swinging over.
- Override for one scene: `elbow={'L': V(1., .15, -.5)}` in `pose`. **x keeps its own sign** (left +, right -), z negative (down), y positive (back), unless there is a measured reason.
- The sleeve is a tube along a rounded path, not two straight pieces: a fillet of radius about .094 to .14 replaces the corner, the rings are spaced again, the seam rolls into the cuff, then the whole middle line is pushed out of the coat (`clear`), **and pushed once more after rounding**. A rounded elbow without the second push sank into the coat.
- `q.bones`, `q.short`, `q.arm_path` are what the checking tools read. Keep them filled if you rewrite the arm.

**The `matrix_local` trap.** Reading `ob.matrix_local` straight after writing it gives the value of the LAST update. The sleeve then followed the hand of the previous picture, and the first picture of every scene had an old sleeve. Always keep the matrix in a variable (`ob.matrix_local = m = ...`) or call `view_layer.update()`.

---

## 6. Posing recipe

1. **Prop first.** Put it where a real person would hold it, close to the body, on the side of the hand that holds it.
2. **Check reach on paper:** shoulder to touch point at most .60. For a fat one add the belly: past his belly there is almost no forward reach.
3. **Hand from the prop:** `fist(gm)` for an upright rifle, `take(...)` for everything else, with the right shape and radius.
4. **Forearm line:** the forearm should come at the prop from the elbow's side, in line with the back of the hand. Choose the direction of the fingers so that they continue the forearm.
5. **Elbow:** leave the default; only then try other directions, measured with `elbow_try.py -- A:24:normal:R` (it prints ten directions with elbow opening, wrist bend, side and camera angle), not guessed. "Elbow right under the hand" sounded right for raised rifles and measured worse (94 degrees at the wrist against 70).
6. **Look at the silhouette.** The forearm must not point at the camera (looks cut off), the elbow must not hide behind the body, the cuff must not cover the hand, faces stay free.
7. **Things that must run through two fists** (a flag pole, a long rod): pose the hands first, read back the finished hand matrices and put the bar through the two grip centres (scene C in `shots2.py`). Gap before: visible. After: 1.5 mm.
8. **Way there and back:** blend with a small outward arc (`F.blend(a, b, k, bulge)`), about .05 to .18. Large bulges threw the wrist out of reach in mid-move and bent it to 69 degrees. For a long way add a middle position in which the fingers lead (`mid` in scenes D and E).

---

## 7. The holds that work

Puppet space: +x = the puppet's own left, -y = forward, z up. `q.HIP` = hip height, `q.TL` = torso length. Gun space: +X to the muzzle (1.12), butt at -.50, wood below the lock from about -.11 to -.32, clean round barrel section around .26.

**Upright rifle, one hand low (the standard).**
```python
gm = shoulder(q, -.30, z=.42, tilt=.10)                      # right side of the body, beside the face
q.pose(gun=gm, gun_ob=q.gun, rifle=True, grips=ONE, hands={'R': fist(gm), 'L': hang(q)},
       fingers={'R': FIST, 'L': dict(shape='rest', other='flat', mix=.35)}, ...)
```
`FIST` = grip, r .034. The fist closes on the WOOD below the lock (gun x about -.15), palm outside, fingers round the front, thumb up behind the wood. Never on the lock, hammer or trigger guard: metal fittings came through the fingers. Index finger stays out of the trigger guard. Butt beside the leg, not through the trousers. Small puppet: a rifle scaled 1.30 to 1.43 for him is too thick for his fingers; his arm comes from the outside, the hand is turned further round, and he holds the thinner part.

**Free arm.** `hang(q)`: hand .12 out from the shoulder, .10 forward, .60 down, palm to the leg, soft elbow. While walking `swing(q, b, w, foot)`: opposite to the leg on its side, each one with his own amplitude (normal .30, small .38, others .20).

**Both fists low** (`LOW`): grips at -.32 and -.11, elbow L `V(.7, .1, -1.6)`. Only when needed. With both arms round and symmetrical they looked like a rubber ring.

**Sitting, hands on the thighs.** `laps(q, .66 to .83, **sit(q))` samples the posed trouser leg. Further forward (.72 to .83) keeps the sleeves off the pouches. The wrist drops 25 to 35 degrees, fingers 35 to 45 degrees down and inward, tips sink 1 to 2 mm into the fluff. On a fat one the thighs are under his belly: use `on_front(q, sg*.44, HIP+.12, (-sg*.80, 0, -.40))`, hands on the sash. Forcing `laps` on him puts both hands inside his coat (it happened again while this skill was being tested; the touch check caught it: "hand L in coat").

**Hand on the heart, on the hip, on the sash.** `on_front(q, x, z, fingers)`: clear of straps and pouches, or the hand lies half inside a pouch.

**Raised rifle (salute).** One hand on wood at -.115, the rifle a bit forward of the shoulder (`pos = sh + (-.29, -.32 to -.455, .34 + .17p)`), elbow R `V(-.65, 1., .10)`, wrist in line with the forearm. The other hand rests on the hip, not on the belt end. Before that, all raised wrists were snapped 90 degrees and the butt cut through the sleeve.

**Flag pole.** Pole in front of him and a bit to the right, grips .25 apart, radius .036, left hand with the palm along the pole, pole then placed through both real fists. Leave space from the neighbour's tail: it hid the hands completely.

**Tea glass.** Hold it by the saucer from below: `take(under the saucer, (.62,-.78,.06), palm up)`, shape `flat` mixed .35 with `rest`. Never by the hot waist. Keep the glass low so the face shows.

**Sugar lump, small things.** `pinch`. The lump sits between thumb and finger until about .13 s before the beat, then the hand opens (`mix` toward `rest` .45) and stays open, empty, on the way back. The hand comes from the side, not from above like a claw. The bowl needs something to stand on (a stump): it floated at first.

**Moustache tip.** `twirl`, turned about 40 degrees so thumb and index are seen, elbow low at the side, both eyes free. Took 4 to 6 variants side by side (`try.py`) to find; do that for every close-up hand on a face.

**Nut at the mouth.** `cup`, r .050, forearm slopes up to the mouth in one line. A forearm going sideways and then bending at the cuff looked broken.

**Paper, map.** `paper`: four fingers behind, thumb in front, tips 1.5 to 2 cm inside the edge, cuff 3 to 4 cm outside it. Hold the edge from the SIDE with the forearm horizontal; near hand for near edge. The sheet curls: take the real position of the curled edge or the fingertips come through the paper. When the sheet turns, one hand closes before the other lets go; in every single picture somebody must hold it.

**Cleaning rod or any stick in a fist.** Right hand cradles the wood from below (`cradle` in scene I: fingers in front, thumb behind, roll .62, r .038, elbow `V(-.55, .15, -1)`). Left fist on the rod, r .0072, thumb toward the tip, and the whole fist stays fixed to the rod for the entire scene. Result: right wrist 5 to 21 degrees (was 49), left 3 to 14, elbow 77 to 99 open. Before: palm to the camera, the right hand completely twisted.

**Lifting somebody by the collar.** Pinch the back of the collar from behind, the forearm visible; let go right after the lift and drop the arm.

**Pushing up a turban, touching a brim.** Pinch the brim, fingers under it, elbow lower than the hand and rounded. A horizontal elbow was a spike ("chicken wing").

**Grip radii that fit:** rifle wood `.034` (rear `.030 x thickness`), wood and barrel together `.037` to `.038`, flag pole `.036` to `.040`, cleaning rod `.0072` to `.014`, walnut `.050`. For a puppet with `scale` other than 1 divide the real radius by his scale.

---

## 8. Every mistake, its cause and its fix

In the order they happened.

| # | What was seen | Cause | Fix |
|---|---|---|---|
| 1 | Hands as knobs with short prongs, all scenes alike | the first hand was a ball with cones and one pose | a real model with bones, knuckles, palm pads, 12 shapes |
| 2 | Thumb on the wrong side, palms to the camera | hand matrices written by feel, mirrored for the other side | handedness rule and `take()` |
| 3 | Hands beside the rifle, tea or map instead of on it | the wrist was placed at the prop | everything placed by the touch point (`contact`) |
| 4 | Hands wrong everywhere: small, thin, dark | hands 40 % too small, thin comb fingers, too smooth, too dark | measure the reference; bigger, thicker, shorter, fuzzier, brighter |
| 5 | First picture of each scene: the sleeve ends beside the hand | `matrix_local` read before an update | keep the matrix in a variable |
| 6 | The hand looks like a furry stick | long arm fur over the hand, wrist as wide as the palm | short fuzz on the hand, narrow wrist, shaded finger gaps, tiny claws |
| 7 | The arm seems to come out of the chest | the elbow pole pointed forward and inward for a hand across the chest; the elbow was inside the body | elbow at the side; sleeve pushed out of the coat; whole-film check for sleeves inside coats (it was in most scenes) |
| 8 | Map: the arm came out of the belly | the far hand reached across | use the near hand |
| 9 | Stretched arms: forearm up to 2.59 times too long, wrists to 117 degrees | the code quietly lengthened the arm when a target was far, and the hand's angle ignored the forearm | fixed lengths, wrist limit 42, props moved to where the arm can reach |
| 10 | Forearm grew and shrank with every step in the march | the same stretching, target moving with the body | the same fix; the pole is placed from the hands |
| 11 | Elbow swung to the other side of the body on the small one | the pole rule flipped when the hand crossed the middle | the rule blends by how far across the hand is; x always keeps its sign |
| 12 | Hidden cuff, hand growing out of the sleeve | the sleeve curve ran past the wrist | straight end piece, cuff ring clear of the palm |
| 13 | Black hole inside the cuff | a hollow tube seen from the front | inner shirt rings roll inward until they touch the wrist |
| 14 | Pouches vanished under a crossing arm | pouches were pressed in too far | press at most .040, only where the arm is |
| 15 | Bad elbows: sharp points, dents, lumps | a tube bent at one corner; folds sharpest at the bend | round fillet, soft gathers only on the inside, extra rings |
| 16 | Right hand completely twisted (cleaning the rifle) | palm turned to the camera to hold the wood from the wrong side | cradle from below; rod in a real fist |
| 17 | Old one: both elbows round, looked like a rubber ring | a symmetric two-hand hold on an upright rifle | one hand low, the other hangs |
| 18 | Tall one's elbow like a stump in the march | upper arm pointing at the camera | other elbow direction; the free arm swings |
| 19 | Little one's sleeve covered his chin | hold too high for short arms | lower grip |
| 20 | Rifle through a trouser leg, a cheek, a sleeve | rifle placed by eye from the front | touch check; butt beside the leg; the lean tested over the whole scene, not in one picture |
| 21 | Metal fitting through the fingers, hand on the lock | grip at a fixed place on the rifle | hold the wood below the lock; slide the other hand to a clean round section |
| 22 | Fingers do not close, or sink in | wrong radius, or a scaled rifle | radius of the real thing divided by the puppet's scale |
| 23 | Claws or fingertips through the paper | a flat sheet was assumed, but it curls | hold on the curled edge, shorter claws |
| 24 | Nobody holding the map for one picture | hand A let go before hand B closed | closing overlaps opening; look BETWEEN the main pictures |
| 25 | Sugar hand stays an O-ring after the drop | the shape stayed `pinch` | open on release, stay open |
| 26 | Fist upside down when the rod is raised | the fist kept its world angle while the rod turned | the fist is defined in rod space |
| 27 | Hand on the collar unreadable, arm "missing" | the arm was hidden behind the other puppet | grab from behind with the forearm visible, let go early |
| 28 | Neighbour's tail over a sleeve, pole behind a tail | puppets too close | more space, tail to the other side |
| 29 | Wrists over 60 degrees in mid-move | large arc in the blend | smaller bulge, a middle pose with the fingers leading |
| 30 | Belt tip came through a sleeve | hands where the belt ends hang | hands on the hips or the side of the sash |
| 31 | Fat one, hands on his sash: a wide dark hole between sleeve and shirt cuff. Found by enlarging every hand of the starter film after the big film was delivered; in the delivered film only short moments of scenes J and M have it | the sleeve is pushed out of the round belly along its whole length, also at its end, so it slipped 4 cm off the wrist; and a thick arm made the end wider than the shirt cuff | the push fades out over the last 30 % (at most .008 stays), the end is never wider than .058; new check `cuffs.py`; see `assets/examples/cuff_hole_before_after.jpg` |

**Names for faults**, useful for lists and for briefs to helpers, so that everybody means the same thing:
*V-pinch* (sharp fold instead of an elbow) · *cut-off arm* (upper arm or forearm points at the camera, looks like a stump) · *chicken wing* (elbow level with or above the hand, out to the side or forward) · *rubber arm* (length changes) · *rubber ring* (both arms round and equal) · *drooping claw* (wrist hangs down, fingers hooked, touching nothing) · *furry stick* (fur hides the fingers) · *rake* (four equal fingers with gaps) · *black bullseye* (hole in the cuff) · *cuff jammed under the chin* · *sling through the wrist* (the rifle's strap crosses hand or cuff) · *rod skewers the fist* (stick passes through the palm, not through the ring of the fingers) · *floating side* (one edge of a map or tray that nobody holds) · *ghost grip* (hand stays closed after letting go).

Two warnings that were wrong: a helper said the rod goes through a finger (close up it did not), and "elbow under the hand" was recommended and measured worse. **Check every claim with your own eyes before changing a good hand.**

`assets/examples/hands_step1_new_hands.jpg` is instructive: its NOW column has good hands but the elbows were still pointed and the person rejected them. `hands_step2_elbows.jpg` is what was accepted, `hands_step3_one_hand_low.jpg` is the last repair.

---

## 9. How a hand moves in stop-motion

- A hand rests 4 to 14 pictures between moves; a move takes 2 to 5 pictures (12 pictures a second).
- The elbow leads, the hand follows a picture later; fingers close last and open first.
- Fingers are never frozen for a whole scene: one or two shift by a few degrees now and then (`handmade.py` does it).
- A hand on something that moves goes WITH it (`carry` for rifles, rod space for the rod).
- The ACTION lands on the beat (the lump drops, the tip twirls); the hand arrives a picture or two before.
- Small repeats stay small: the person dislikes bobbing.

---

## 10. How to check hands

In this order; each step catches what the one before cannot.

1. **Arithmetic** (`./check_all.sh AB`, about a minute for a group of scenes, no pictures)
   - `bones.py` then `bones_sum.py`: `arm` must be 1.00 everywhere; no SHORT; WRIST over 50 is wrong; a jump over 25 degrees means the hand flips between two pictures.
   - `arms.py` then `arms_sum.py`: elbow `open` under 70 = sharp fold; `wrist` over 40; `side` under .6 = the elbow is in front of the chest; `cam` over .85 = the arm points at the camera (look at it: hands on a fat belly always say this).
   - `touch.py`: rifle through head, coat or leg; sleeve inside the coat; hand inside coat or head.
   - `poke.py`: pouches and belts inside a sleeve. `deepest` is the distance to the middle of the sleeve: .045 and more is only touching; under .035 look at the picture.
   - `cuffs.py`: the dark hole at the wrist, when a sleeve end slips off its shirt cuff.
   - `pole_gap.py` for bars through fists.
2. **Hairless draft** (`./draft.sh`): the arm's line, elbow, handedness, holds.
3. **Cut-outs of each hand through the whole scene** (`strips.py`): shows flips and stretching at a glance.
4. **Furred main pictures, each hand enlarged 4 times** (`look.py`). Say for each hand of each puppet: what holds what, where is the thumb, where is the elbow, which way does the palm look, can I follow the arm. If you cannot say it, it is wrong.
5. **Between the main pictures**, at least one picture for every quick move.
6. **Several versions side by side** (`try.py`) for a hand near a face. Choose with the eyes.
7. **Show the person** the enlarged hands, not only whole scenes, before the long render.

**A check that says "clean" must first be proven.** `BREAK=1 blender ... touch.py` puts the old mistakes back; it must then complain. It was blind three times: it ran without really posing the puppets, its limit was too mild, and it read the last picture's matrices. Arm LENGTH was never measured until the person saw the stretching.

---

## 11. New animals, new props, new holds

- **New body:** set `arm` in `SHAPE`, then test the four basic poses first (rifle low, hanging, on thighs or sash, hand to face) before writing any scene.
- **New animal:** keep the hand model and change `SIZE`, claw and colour. Paws with fewer or shorter fingers: change `ROOT`, `LENGTH` and `POSE`, then run `blender -b --factory-startup --python-exit-code 1 --python test_hands.py -- --check` (bone lengths constant, pads on the bar, no finger inside another or inside the palm, all shape blends; about a minute) and `-- --sheet` for the picture of all shapes (`look_hands/sheet.png`).
- **New prop:** measure its real radius where it is held, find the clean part of it, decide which hand is nearest, and write down in one sentence how a person holds it. Then use the recipe in section 6.
- **New hold:** draw it alone in a hairless draft, front, side and back, before using it in a scene.
