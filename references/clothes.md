# Clothes, belts, fabric and flag

The second hardest part after the hands. The complaints, in order: clothes not in the felt style; fur mixing with the cloth; belts wrong in several places; the flag stiff, pale and not in the style; and at the very end one belt that went inside the legs when sitting.

**Contents**
1. The short version
2. What makes doll clothes look sewn
3. The layers of one costume, inside to outside
4. Sleeves and cuffs
5. Trousers
6. Sash, knot and hanging ends (the hardest cloth)
7. Leather belt, pouches, chest strap
8. Turban and headscarf
9. Fur against cloth
10. Flag and other free cloth
11. Every mistake, its cause and its fix
12. How to check clothes
13. Making a different costume

---

## 1. The short version

1. **Clothes are rebuilt for every picture from the posed body.** Nothing is skinned, nothing is parented and hoped for. Each part asks the part below it "how far out are you here?" and lies on top.
2. **Order of building = order of wearing:** body, shirt, coat, sash, leather belt and strap, sleeves, trousers, pouches, knot, ends, then fur trimmed against all of it.
3. **Things worn on top never go inside things below.** Belt, knot and ends lie ON the trousers in every pose: standing, walking, sitting. Check sitting first; that is where it breaks.
4. **Soft, heavy, few folds.** Thick felt makes broad folds. Thin sharp creases read as plastic or paper.
5. **Nothing straight, nothing symmetric.** Ends hang at different lengths, wraps tilt, stitches wander. Rulers and mirrors give away the computer.
6. **Cloth must look sewn:** cream piping on the edges, running stitches, bead buttons, turned cuffs, fringe.
7. **Fur never comes through cloth.** `clearfur.py` handles it; every new piece of cloth must be registered with it.
8. **Look at each knot, each cuff and each hem enlarged** in every scene, in a real furred picture.

---

## 2. What makes doll clothes look sewn

Learned by comparing with the reference film, after the first clothes were rejected (they were smooth cartoon suits with white shoes):

- **Two fabrics only:** thick matted felt (coat, trousers) and coarse woven cotton (shirt, sash, scarf). `mat_felt` and `mat_cloth`. UVs are in puppet units, so thread size is real and the same everywhere. A pattern scaled per object looks printed.
- **Felt:** matted noise at three sizes (about 70 for matting, 9 for blotches, 240 for fibres), roughness .97, sheen .5, bump .75 with distance .0045, plus a real fuzz of short curves on the surface (`Loft.fuzz`, about 6,000 to 9,000 per piece, length .011). The fuzz at the outline is what the eye believes.
- **Muted natural dyes:** olive, slate blue, bottle green, tan, sand. Two of them get woven stripes. Sash and scarf carry the pattern and the only strong colour. Everybody has his own mix (`CAST` in `models.py`).
- **Cream yarn piping** (radius .0085 to .010) on lapels, neck, cuffs and trouser ties.
- **Running stitches** (`Cord(..., dash=2)`, radius .0036) beside each seam. Small, but they sell the scale.
- **Bead buttons**, radius .013, two rows, slightly uneven.
- **Baggy trousers with pleats**, tied at the ankle, bare paws. No shoes: white shoes were the first thing that looked wrong.
- **Pattern size:** the scarf's net pattern was too fine at `f = 25` (a grey blur on a small turban) and right at `f = 15`. Bigger number = finer pattern. Sash stripes run ALONG the strip (they use `u`), as in a wound cloth.
- **Leather:** dull, dark brown, slightly bent across its width, never a perfect flat ribbon.

---

## 3. The layers of one costume

All made with `Loft` (a tube of rings, `set(grid)` each picture) in `Squirrel._clothes` and wound again in `Squirrel.pose`.

| Layer | Object | How it finds its place |
|---|---|---|
| Shirt | `shirt` | torso x .93 to .965, fine gathers |
| Coat | `jacket` 72 x 34, open in front (`_open(v)`) | torso + folds `W`; blouses out .016 above the sash, pulled in .010 under it, a shallow groove under the leather belt |
| Lapels | `collar` x 2 with piping and stitches | follow the edge of the opening |
| Sash | six strips `sash` 24 x 120 | coat + folds + .034, each strip tilted differently |
| Knot | `klink` (gathered cloth from wrap to knot), `knot`, two ends `kends`, 8 fringe cords each | see section 6 |
| Leather belt | `belt`, width .036 | `band()`: on top of coat, folds, lapels |
| Pouches x 3 | `_pouch` | ride on the belt's real position |
| Chest strap | `strap`, one closed loop, width .046 | `band()` |
| Sleeves | `slv` 40 x 70, last 13 rings in trim cloth | rounded arm path |
| Inner cuffs | `cuff` 30 x 7 | ring at the wrist |
| Trousers | `leg` 60 x 72, `pelvis` | hip, knee, ankle, then `cinch` under the sash |

Two helper functions do most of the work, reuse them for any new piece:
- `fold(q, A)` = how far the coat's folds stand out at height q and angle A.
- `outside(q, A)` = the lift that clears everything worn there, including lapels and the open shirt front. `band()` lays any strap over that, spans hollows and never sinks into a fold.

---

## 4. Sleeves and cuffs

- Path: smooth curve shoulder, elbow, wrist, then a round fillet in place of the corner, then evenly spaced rings. Radius along the arm `.080 .092 .083 .074 .064 .061 .0675 (turned cuff) .064 .0575`.
- **Folds:** soft gathers only on the inside of the elbow, width from the bend angle. First version: sharp creases exactly at the bend = dents. Second: no folds = "smooth tubes". Third, right: a few soft gathers inside, a clean round outside. For an elbow open 45 degrees the outside radius should grow from about .027 to .137.
- **Straight end piece** before the wrist, or the cuff tilts over the hand and hides it.
- **Turned cuff** in trim cloth with piping at rings 57 and 69; the shirt cuff shows .01 to .02 below it.
- **The end of the sleeve stays on the wrist.** Whatever pushes the sleeve (belly, coat, rounding) must fade out before the end; `cuffs.py` measures it. On the fat one it had slipped 4 cm and left a dark hole.
- **Close the hole:** inner shirt rings shrink `.0575 .0490 .0405 .0290` until they touch the wrist. A tube that simply ends shows a black bullseye as soon as the hand points at the camera.
- The sleeve is pushed out of the coat (`clear`, distance `.066 + .30 x belly`), smoothed, rounded, pushed again.
- The sleeve head sits under the coat's shoulder; do not let the coat's armpit folds reach into it.

---

## 5. Trousers

- Rings follow hip, knee, ankle; radius `.140 .172 .182 .168 .138 .092 .062 .066` x `limb`. More `limb` for the fat one (1.26).
- The cloth slumps over the ankle tie and **comes down round the shin**. First version bunched up in front like an open bag with a bare shin behind it, visible in every walking close-up.
- `cinch()` gathers the top under the sash: near the sash the cloth may not be further out than the coat, further down it billows freely. Without it the trousers of the fat one burst over the sash.
- While walking (`hip > .85 HIP`) the sides and back stay strict, only the front is free for the lifted knee.
- `dent()`: while walking the soft thigh gives way under the knot, instead of the knot jumping.
- Sitting: the thigh stands out further in front than anything planned for a standing body. **Everything worn at the waist has to be tested sitting.**
- Knees apart (`knee_pole` x about .35 to .6) so the belt ends have somewhere to hang.

---

## 6. Sash, knot and hanging ends

This is where the last rejected version failed: the belt ends went inside the legs.

**What was wrong.** The knot and the ends were placed from the belt outward by a fixed amount. When a puppet sits, his thighs come further forward than that, so they swallowed the knot and about half of each end: three whole scenes (58 % of the little one's ends hidden, 26 to 30 % on others). While walking, a lifted thigh did the same for a few pictures. On the fat one trouser cloth came through the lower wraps (up to 669 pixels).

**How it works now** (all in `pose`, after the legs are built):
1. `Cloth(grids, pos, lateral, normal)` shoots rays at the finished trousers and pelvis and answers: how far out is the cloth at (sideways x, down z)?
2. **Knot:** `over` = how far the thigh stands in front of it. Then `ride` (goes up at most .050) and `push` (comes forward, with a soft start so that it does not jump). Walking: only 30 % of both, and the thigh is dented instead. This took the knot's jump from 8 cm to 2.5 cm.
3. **Sitting knot:** turned 1.15 rad onto its side, flattened to `(.78, .95, .97)`: it rests on the lap.
4. **`klink`:** a gathered bit of cloth from the wraps over the lap into the knot. Without it the knot looked cut off from the belt.
5. **`Bed(cloth, ride, push)`:** the same surface with steep steps bridged, so that cloth hangs over an edge and does not copy it.
6. **Ends:** 19 x 11 grid. Every thread finds its own way over the leg: distance `max(free fall, bed + .012)`, length measured along the path so that the end does not get longer. `way(e, J)` moves the ends apart quickly over the lap, then straight down by their own weight, with a small wave.
7. **Lengths:** `(.18 + .04e) x pk`, one longer than the other; a little longer when sitting.
8. **Fringe:** each cord starts at the end's last thread, is pushed outside the cloth by .010 and hangs free. Straight stiff fringe poked into the ankle cuff.

**Rules for any hanging cloth:** gravity wins (never sticking out like a flag, never "a card floating"), it follows the leg with a picture of delay, its tip settles a moment after the beat, it is never ruler-straight, and it never enters a leg, a hand or a sleeve.

**Sash wraps:** six strips, pleats that twist slowly along the strip (`f1 = 5B + ...`), each tilted by its own amount. Hanging lower than the pelvis top. Fuzz .010.

See `assets/examples/belts_before_after.jpg`.

---

## 7. Leather belt, pouches, chest strap

- First version: pouches floated in front of the coat, the strap ended in mid-air at the back, the sash sank into the coat, trousers came over it. Cause: each was placed by its own guess. Now all of them ask `outside()`.
- The strap is **one closed loop** over the right shoulder and round the back. Look at the back too (`models/4 all round`): turning puppets show it.
- Pouches: scaled by `pk` (the small one has small pouches), hang clear of the sash (`zp`), follow the belt's real distance, tilt with the body.
- **An arm across a pouch presses it in**, at most .040 and only near the arm. At first it pressed without limit: the middle pouch vanished and white trim showed under the belt.
- Three pouches at `(k-1) x .068` around the front; the outer ones are where forearms pass. For hands on thighs bring the hands further forward so the sleeves clear them.

---

## 8. Turban and headscarf

- A jamana: a small cap, nine wound strips, low and wide (`scale .90 .92 .72`), tassels on the brow side, one tail with knotted fringe behind the ear.
- Never the same tilt twice (`tilt` in `CAST`). The little one's is too big for him: that is his joke.
- The tail (`scarf`) lags behind the head: `.16 x speed`.
- Ears come out beside it; keep the ear root free of wraps.
- When somebody pushes the turban up or it is knocked down, the barrel or the hand must really TOUCH it on the beat. It stopped just short for two versions and the joke did not land.

---

## 9. Fur against cloth

- The fur is grown in the rest pose and moved with the body. When the coat moves, hair comes through collars, cuffs, hems and the sash, and the clothes seem to melt into the fur.
- `clearfur.py` runs for every picture (about 1 s for four puppets, plain arrays, no Blender evaluation):
  - treats every piece of cloth as a tube and asks for each hair point whether it is inside;
  - hair rooted **outside** cloth (cheeks over a collar, tail over the sash) is pushed out on top;
  - hair rooted **inside** cloth (chest under the coat) is hidden completely;
  - hair at cuffs and hems is clamped inside the opening.
- Result: 41,653 to 77,826 hair points inside cloth before, 0 after.
- **Every new garment has to be added to its list of tubes** (`self.waist` is the sash's outer surface, made for this). Otherwise the fur grows through the new piece only.
- It must use the current matrices, not `matrix_local` from the last update (same trap as the hands).
- Test: `test_clearfur.py`.

---

## 10. Flag and other free cloth

- Rejected flag: thin, evenly waving, printed-looking, pale. "very stale".
- Accepted (`flag2.py`): three strips of thick dyed wool sewn together, a felt sun with 21 rays stitched on **both** sides, running stitches, frayed loose end, heavy leaning folds (cloth hangs from its top corner), colours deep and saturated: red `(.46,.004,.008)`, white `(.70,.64,.52)` slightly warm, green `(.004,.135,.030)`, sun `(1.,.41,0)`. "Bolder" meant deeper, not brighter.
- White is never pure white: it burns out next to grey sky.
- The flag moves with its own slow wave (phase `ph`) plus a snap a beat after the carrier stops.
- Keep it straight and readable for at least two beats: it is the emotional picture of the film.
- For a real flag check colours, order, proportions and the number of rays before building.
- Map, paper, blanket: same principle, the holder's hands decide where the edge is, and it curls (`MAPY`).
- Sandbags: burlap `(.300,.204,.106)`, thread 92, strong bump, tied with twine. They need weight: flattened where they lie on each other.

---

## 11. Every mistake, its cause and its fix

| # | What was seen | Cause | Fix |
|---|---|---|---|
| 1 | Smooth cartoon suits, white shoes | designed from imagination | study the reference's seams first; felt, piping, stitches, bare paws |
| 2 | Turban too small with a pattern too fine to read | pattern set by the object, not by how it looks in the film | bigger turban, coarser pattern (25 to 15), wraps with sharper pleats |
| 3 | Clothes as smooth tubes | no folds, no fuzz | broad folds from armpit and waist, short fuzz on the outline |
| 4 | Pouches floating, strap ending in the air, sash sunk in the coat | each placed by its own guess | `outside()` and `band()`, one closed strap |
| 5 | Trousers bulging over the sash | no gathering at the waist | `cinch()` |
| 6 | Bare shin behind a bunched trouser leg | the cloth ended above the ankle | cloth comes down round the shin, tie and slump |
| 7 | Sash ends sticking out like a flag | placed along the body's normal | let them hang, find the cloth below |
| 8 | Fur through collar, cuffs, hem, sash | hair not aware of moving cloth | `clearfur.py` |
| 9 | First picture of each scene had old sleeves | `matrix_local` read before an update | keep the matrix in a variable |
| 10 | Black holes in cuffs | open tube | inner rings close to the wrist |
| 11 | Pouches disappeared, white marks under the belt | pressed in without a limit | limit .040, only near the arm |
| 12 | Elbow creases sharp, later too smooth | fold depth independent of the bend | soft gathers inside only, from the bend angle |
| 13 | Collar covering a chin, cuff under a chin | arm or lean too high | lower hold, less hunch |
| 14 | Belt tip through a sleeve | hand resting where the ends hang | hand to the hip or the side |
| 15 | Knot and ends inside the thighs (sitting) | fixed distance from the belt | `Cloth`, `ride`, `push`, `Bed` |
| 16 | Ends sinking for a few pictures while walking | thigh lifts through them | per-thread path, `dent()` |
| 17 | Knot jumping 8 cm between two pictures | hard switch between "free" and "pushed" | soft-plus, 30 % while walking |
| 18 | Knot looks detached, ends like rulers, knot too large and flat | first repair was only geometry | `klink`, `way()`, smaller knot. Repairs need a second look at the LOOK |
| 19 | Trouser cloth through the lower wraps (fat one) | belly leans, cloth under the sash comes forward | the seat goes in under the sash too, however far he leans |
| 20 | Fringe in the ankle cuff or the sandbag | fringe followed the end's direction | fringe hangs down, pushed outside |
| 21 | Flag stale, pale | thin sheet, even sine wave, weak colours | sewn wool strips, leaning folds, deep colours |
| 22 | Sandbag end through a stump, sugar bowl in mid-air, walnut hovering | props placed by eye from one camera | every prop stands on something; look from the side |
| 23 | Turban joke not landing | barrel stopped just short | move until it touches, on the beat |
| 24 | Dark hole beside the fat one's shirt cuffs | the push away from the belly also moved the sleeve's end; a thick arm made the end too wide | fade the push out over the last 30 %, end never wider than .058, check with `cuffs.py` |

---

## 12. How to check clothes

1. `belts.py` + `belts_sum.py`: how much of the knot and each end is covered. Must be 0.00 in every picture; also run it on sitting AND walking scenes.
2. `holes.py`: pixels of trouser cloth showing through the sash. A steady small number (70 to 100) is the normal seam. Several hundred = a hole. The sash's own knot pieces (`_kn`, `_klink`) are left out of it.
3. `jump.py`: how far the knot and the ends move between two pictures. Compare with how far the leg moves. Ends may move as much as the leg; the knot should not.
4. `belt_crops.py`, `belt_zoom.py`: the belt area of every picture side by side.
5. `belt_sheet.py`: quick hairless view of the whole costume from several sides. Then `stills.sh` + `look.py`: furred close-ups of the belt of each puppet in each scene. The furred close-ups are what found the ugly ones (stiff ends, a knot that looked cut off).
6. `touch.py` and `poke.py` for pouches, sleeves, coats.
7. `test_clearfur.py` for fur in cloth.
8. Eyes: collars, cuffs, hems, belt from front, side and back, sitting, walking, reaching.

Prove each check once on the old, wrong version.

---

## 13. Making a different costume

1. Collect pictures of the real garment (front, side, back, sitting). Write down: layers, order, what is tied to what, where it is loose, what hangs.
2. Keep the body and the helper functions; replace pieces in `_clothes` and their `set()` in `pose`. Start from the nearest existing part: a skirt or robe from `leg`/`pelvis` with one tube, a cape from the coat's back half, a belt from `band`, a hat from `_turban`.
3. Give every garment: material in real thread size, piping or hem, stitches, fuzz, two or three broad folds driven by the pose.
4. Register it in `clearfur.py`.
5. Test poses, in this order: standing, **sitting**, big step, arm up, arm across, leaning. Fix sitting before anything else.
6. Real cultural or historical clothes: check the details (how a sash is wound, which side a jacket closes, how a scarf is tied) and show the person the model sheet first. For the Peshmerga film: jacket and baggy trousers of one cloth, wound sash (shutik), patterned headscarf (jamana), ammunition pouches.
