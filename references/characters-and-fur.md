# Characters and fur

What was rejected on the way: squirrels that did not look like the reference, thin cheeks, wrong body shapes, fur that did not look like squirrel fur, and models put into scenes before anybody had approved them. What was wanted: a cast of different bodies (fat, normal, small, skinny, old). The last correction was fatter cheeks for the regular one.

**Contents**
1. Order of work
2. Shape: what the reference puppets really look like
3. Faces
4. A cast of different bodies
5. Fur that looks like wool
6. Tails, ears, feet
7. Showing the models
8. Mistakes, causes, fixes
9. Adding a character, adding another animal

---

## 1. Order of work

1. Look at the reference puppets enlarged: head front, side, three-quarter, hands, feet, tail, clothes. Write down proportions as numbers (ratios to head height).
2. Build **one** puppet. Put it beside the reference in the same light and size and list the differences in words. Fix. Repeat until the list is short. The first film was made before this was done and was rejected as a whole.
3. Then the other bodies, changing only `SHAPE` and `CAST`.
4. Model sheets to the person: line-up, faces, one puppet all round, props. **Wait for the yes.** Nothing goes into a scene before.

---

## 2. Shape

Real felted squirrels are small animals in clothes, not cartoon mascots:
- **Head:** narrow crown, widest just below the eyes, full cheeks, round jaw sitting in the collar, short and wide muzzle, no long snout. Eyes on the SIDES of the head.
- **Body:** narrow sloping shoulders, pear shape, short crouched legs, long bare hind feet, big tail as high as the head.
- **Arms** short and soft (see `hands.md`).
- `PROF` = heights from hem to neck, `rx`/`ry` = half width and depth at those heights. Change these to change a body. `belly` pushes the front out and shifts the sash below it.

Cheeks: `cheek` = width under the eye, `jowl` = lower fullness, `puff` = separate cheek pouches at the front. The regular one needed `cheek 1.38, jowl 1.44, puff 1.6` before the person was happy; the earlier 1.0 and flat colour looked thin. Colour helps: a golden spot on the puff catches light.

---

## 3. Faces

- **Eyes:** glossy black beads (radius .0535) sunk in sockets, a thin felt ring (cream to gold, `.0520 / .0080`). Rings too thick or too pale = goggles. A small sharp highlight from the key light is what makes them alive.
- **Lids:** open they are tucked behind the ring. A lid that is set a few degrees askew makes a permanent frown: the regular one looked angry until `calm = 1`. The lid radius is slightly larger than the bead (.0562).
- **Muzzle:** white whisker pads and chin, blended, not a white ball. Pink-brown nose, a fine dark line below. Whiskers few and thin.
- **Brows, moustaches:** `brow=True`, `stache=(colour)`. The moustache is its own tuft with two tips that can be twirled.
- **Colour zones** (`_headcol`): darker crown, brick-red sides, gold in front of the eye and on the bridge of the nose, white pads, chin and throat. Edges broken by noise.
- Chipmunk = the same head with stripes (`wool='chip'`).

---

## 4. A cast of different bodies

| Name | Idea | Main numbers |
|---|---|---|
| normal | calm hero, full cheeks | cheek 1.38, jowl 1.44, puff 1.6 |
| fat | big belly, small steps, always eating, dark moustache | rx to .425, belly .130, arm 1.26, limb 1.26, torso .60, stance 1.60, open coat |
| skinny | tall, stiff, long neck | torso .74, leg 1.24, arm 1.14, limb .84, neck .055 |
| small | child, oversized turban and rifle | scale .70, head 1.22, eye 1.20, turban 1.20 |
| old | grey, hunched, white moustache and brows | hunch .17, belly .045, arm 1.10, torso .55 |
| chip | chipmunk with a striped face | wool chip |

Sizes: hip / head / top height: normal .575 / 1.34 / 1.76, fat .517 / 1.24 / 1.66, skinny .675 / 1.61 / 2.08, small (x .7) .89 / 1.27, old .533 / 1.18 / 1.60, chip .575 / 1.34 / 1.68.

Rules:
- Silhouettes must differ: you should know each one as a black shape.
- Each has his own wool colour, coat colour, stripes, sash, scarf, tilt of the turban, walk and joke.
- Different bodies break the same pose in different places: what works on the normal one fails on the fat one (belly in the way), the small one (rifle too thick for his fingers) and the old one (hunch pushes the head into the collar). Test every pose on the body that does it.

---

## 5. Fur that looks like wool

The first fur was even, long and orange, and did not look like squirrel fur.

- Two layers: **dense short lying underfur** and **longer, thinner guard hairs** (10 % of the number, 1.75 times the length, .62 of the thickness).
- **Dark roots, light tips** along each hair (`root .34`, `tipc 1.22`; guard `.55 / 1.60`). This one step gives depth. Without it the fur is a flat orange mass.
- **Clumps:** hair tips gather to a few leaders (`clump .35`, `lock 18`), each lock with its own tone.
- **Grooming:** direction from nose over the forehead to the neck, down the cheeks, along the limbs. Not random, not combed: neighbouring hairs lean together (`tuft` noise).
- **Undyed strands:** 8 % of the hairs are paler.
- **Colour variation** at three scales: zones, locks, single hairs.
- **Lengths:** face .005 to .014, cheeks longer, back of the hand .004 to .019, tail long. Felt surfaces use short crossed fibres plus a thin halo of strays: `felt()`.
- Material: Principled Hair with per-point colour (`fcol`), roughness .42, gamma .80.
- Colour: brick red, not orange. `red` side `(.38,.040,.010)`, top `(.25,.021,.008)`. In warm light orange turns to neon.
- Puppets far away: lower `detail`; fibres become fewer and thicker (`self.w`), otherwise memory runs out with four puppets.
- The denoiser eats fine hair at low samples: 18 samples with the ACCURATE prefilter at .75 size was the balance. Look at a real picture, not at the viewport.
- **Wool moves a tiny bit when somebody touches it.** Four alternative lies of the same wool, mixed at .13, changed with a probability of .80 for a puppet that was touched and .25 for one that was not. Our first version changed far too much and boiled.

---

## 6. Tails, ears, feet

- **Tail:** big, crimped wool (`crimp`), dark core and light rim. It swings against the hips and arrives late. It hides neighbours: turn it away or leave space. Its rim burns out in the back light: lower the tip brightness.
- **Ears:** tall, narrow, pink and slightly see-through inside, wispy red tips standing straight up. The tips once crossed each other in an X: groom them with `raw=True`. They twitch, react late, droop when tired.
- **Feet:** long bare feet with short claws and furry shins, scale 1.16. No shoes. The paws are also the joke in the marching scene, so they must hold a close-up.

---

## 7. Showing the models

`models.py`: `-- one <who> front quarter side back face face34 facing`, then the sheets `cast`, `faces`, `turn`, `rifle`, `cheeks` (12 to 17 s a view). `sheets.py` puts them on labelled sheets.

- Send the line-up first, then the faces large, then one puppet all round, then the prop.
- Say honestly what is still different from the reference.
- Ask one question: are these the characters? Change only what is named: in our case five were approved at once and only one face was reworked.
- After the yes make a safety copy of `squirrel.py`. Approved characters are not improved "in passing".

See `assets/examples/cast.jpg`, `faces.jpg`, `all_round.jpg`.

---

## 8. Mistakes, causes, fixes

| What was seen | Cause | Fix |
|---|---|---|
| Whole cast rejected after a finished film | models never shown | model sheets and a yes come first |
| Thin cheeks (twice) | skull built from imagination, then too careful | measure width below the eyes, add `puff` and golden colour |
| Snout long and bulbous, white ball | muzzle too large, pads too white | shorter, wider, blended |
| Goggle eyes | thick pale rings, no sockets | sunk eyes, thin rings |
| Regular one looks angry | lids askew after the eyes were turned forward | `calm` |
| All alike | one body with different coats | `SHAPE` with really different profiles |
| Fur too orange, flat | bright dye, one tone along each hair | brick red, dark roots, light tips |
| Neon tail rim, white ear tips | strong back light on pale tips | darker tips, rim light 70 W |
| Ear tips crossed | groomed along the surface | raw direction |
| Fur boils | whole coat re-made each picture | small shift, only where touched |
| Memory full with four puppets | 1.9 million hair points each | `detail` per character and distance |

---

## 9. Adding a character, adding another animal

**New squirrel:** a line in `SHAPE` (squirrel.py) and one in `CAST` (models.py), its name in `CASTN` in `handmade.py`, its walk in `GAIT` and its arm swing in `swing()` (shots2.py). Names that begin like an existing one (`fatfull`) take over his settings in `handmade.py`. Then run the four basic hand poses and the sitting test.

**Another animal:** start from the nearest part and keep the interfaces (`pose`, `headat`, `hand`, `bones`).
1. Head: ellipsoids in `_head` (skull, cheeks, muzzle, jaw), eye position `E`, muzzle end `My`, colour zones in `_headcol`.
2. Ears and tail: own builder functions; keep the empties so that `ears=` and `tail=` still work.
3. Wool: a palette in `FUR`, length and groom functions.
4. Paws: `hands.py` numbers, feet in `_paw`.
5. Check beside photographs of the animal and of felt puppets of that animal. Felt simplifies: fewer details, bigger shapes, clear colour patches.
6. Show the model sheet again. It is a new approval.
