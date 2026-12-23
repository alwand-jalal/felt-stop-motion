# Look, light, set, props

**Contents:** 1 What this style is · 2 Light · 3 Camera · 4 Set · 5 Rifle and other props · 6 Colour: measure both · 7 Mistakes, causes, fixes · 8 Another place, another mood

---

## 1. What this style is

Real needle-felted puppets, sewn clothes, a miniature landscape on a table, a **painted canvas** as the sky, cotton wool as mist, one warm lamp, a macro lens, a camera that does not move. Everything small, soft, slightly dusty. If a picture looks like a landscape with animals in it, it is wrong; it should look like a table with puppets on it.

Signs that sell the small scale: shallow focus, big fibres, thick grass blades, stones with paint on them, thread thickness, visible canvas behind.

---

## 2. Light (`stage()` in `film2.py`)

| Lamp | Place | Size | Power | Colour | For |
|---|---|---|---|---|---|
| Key | (-3.1, -3.3, 3.3) | 1.3 | 330 | (1, .74, .47) | the warm lamp from the left |
| Fill | (3.6, -2.6, 2.2) | 2.6 | 38 | (1, .88, .74) | a sheet of card giving a little back |
| Rim | (2.2, 3.4, 3.4) | 1.4 | 70 | (1, .90, .78) | soft edge on the fur |
| Backdrop | (0, 5.0, 7.5) | 6 | 300 | (.86, .90, 1) | the canvas |

World (.40, .42, .46) at .13. Exposure .30. View: AgX, Medium High Contrast.

- Key against fill about 9 to 1. More fill makes it flat and plastic.
- Backdrop dark: tint .40 brightness, .42 saturation; ridge .34/.45; mist .30/.5.
- A strong rim light turns red fur neon and burns out ear tips. 120 was too much, 70 is right.
- The lamps vary by less than 1 % from photograph to photograph (`handmade.py`): real lamps do.
- Campfire: `fire_flicker`, a little slower and smaller than your first idea.

---

## 3. Camera

- **Locked.** No pans, no zooms, no shake. The cut is the only camera move.
- Lens 52 to 88 mm, 3.5 to 8 units away, slightly above the eyes of the puppets or at their height. `fstop` .24 to .42 (internally x 2.15). Portraits and close-ups .24, groups .36 to .42, so that all faces of a group are sharp.
- Focus on the eyes or on the acting hands, not on the body centre.
- Mix sizes: wide group, close group, portrait, detail (hands, feet), wide with the flag. The 14 cameras of the finished film are at the bottom of `shots2.py`.
- Leave air above the ears and room for tails and rifles.
- Same size and speed as the reference: 1608 x 1078, 24 frames a second.
- Settings that keep it clean: 5 light bounces, 12 transparent, denoiser with ACCURATE prefilter, fixed seed 7. With a changing seed the still background crawls.

---

## 4. Set

- **Backdrop:** a painted canvas: smoky grey, soft clouds, faint mountains. No photo, no gradient sky.
- **Ground:** golden dry grass, moss at the front, soil between, stones and pebbles. `F.mountains`. Shorter moss (`stage(moss=.6)`) when feet matter: tall grass hid every footstep.
- **Wall / cover:** burlap sacks tied with cord (`sack_wall`, `sacks`), or stones (`stones`, `wall`). Sacks need weight: `sag`, `tip`, flattened contacts, a different size each.
- **Seats:** sacks lying down, stumps (`stump`). Everybody sits ON something, everything stands ON something.
- **Mist:** cotton wool between the ridges, very little.
- Behind the group a dark calm area; the warm fur stands out by itself.
- Look at the set from the side once in every scene. From the front a floating bowl looks fine.

---

## 5. Rifle and other props

- The first rifle was a clean detailed AK model: too sharp, too real, not in the style. Then a hand-painted one, still wrong. Then, because the rifles had to be like those of the reference film, a long felt-film rifle like the reference's: dark walnut painted by hand, brushed pewter barrel with bands, woven striped sling, slightly crooked. `rifle.py`.
- Everything is hand-made: uneven edges, brush strokes, dents, paint a little over the line. `_hand_sculpt_bmesh` and the paint materials in `neon_assets.py`.
- Gun space: +X to the muzzle at 1.12, butt at -.50, wood for hands from -.11 to -.32.
- Scale props to the person who holds them. The little one's too large rifle is a joke, but his fingers must still get round it.
- Barrels lean differently. Nobody's finger on a trigger.
- Other builders: map, binoculars, flag (`flag2.py`, not the old one in `neon_assets.py`), campfire, stone wall, tea glasses, sugar bowl, walnut, cleaning rod, moustache.
- For real things with meaning (a flag, a uniform, a place), check the facts first.

---

## 6. Colour: measure both

`colour.py <reference> times <ours> pictures` prints brightness and colour. Grade until the rows agree, then compare by eye side by side.

- Reference: mean .39 / .31 / .24 (red, green, blue). Ours at the end .39 / .31 / .23.
- Curve used in `join.py`: `0/0 .10/.095 .18/.232 .28/.325 .55/.625 .75/.79 1/1`, vignette PI/14.
- First too bright and blue, then after darkening the set too dark and brown because the old curve was still used. **When the light changes, measure the grade again.**
- Look at a still with the film's own curve (`lay.py` applies it to full renders). Raw renders look duller than the film.

---

## 7. Mistakes, causes, fixes

| What was seen | Cause | Fix |
|---|---|---|
| Looks like a game or cartoon | clean props, even light, blue sky | dusty materials, one lamp, painted canvas |
| Too bright and blue | mountains and mist lit like a landscape | tints, backdrop 300 W, low world light |
| Too dark, brown | old grade on new light | measure again |
| Neon fur edges | rim too strong | 70 W, darker tips |
| Bare ground | too little grass and moss | golden grass, moss, pebbles |
| Feet hidden | grass too high | `moss=.6` |
| Background crawls | seed changes | fixed seed |
| Rifle too real, then still not like the reference | copied the real weapon and not the film's prop | copy the style of the reference prop |
| Map in front of a face, tail in front of a rifle | placed without a camera view | look through the camera in the draft |
| Flag pole dragging on the ground | too long for the smaller puppet | base raised |
| Floating bowl, stick through a stump | seen from one side only | side view |

---

## 8. Another place, another mood

Keep: locked camera, macro lens, one warm lamp, painted backdrop, small dusty things. Change: backdrop colour and motif, ground cover, seats, one or two typical objects. Snow = cotton wool and salt, not white plastic; forest = twigs and moss; kitchen = real-looking tiny crockery; night = blue canvas and one lantern as the key.
Make one still of the empty set first, one with one puppet, and show it before building the scenes.
