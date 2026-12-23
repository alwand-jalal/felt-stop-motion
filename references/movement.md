# Movement: how stop-motion moves

What was wanted, step by step: smooth pictures; movement like the reference and like Shaun the Sheep; much less bouncing; a real stop-motion feel; better head movements; a natural walk, and a different one for every squirrel.

These pull in different directions. What they mean together: **soft, continuous acting, photographed on twos, with the small unevenness of a hand, and almost no bobbing.**

**Contents**
1. The three versions and what was wrong with each
2. Numbers from the real film
3. The method: smooth acting first, then the animator's hands
4. Heads and eyes
5. Bodies, breath, bounce
6. Walks
7. Arms, rifles, things carried
8. Follow-through
9. Mistakes, causes, fixes
10. Checking movement

---

## 1. The three versions

1. **Snappy:** every move in one or two big jumps, then frozen. 35 to 52 % of the pictures did not change. It hit the beat, but it looked like a slide show.
2. **Smooth curves:** eased moves, overshoot, everybody bouncing to the music. On the beat, but like computer animation, and far too much bouncing.
3. **Smooth acting + hand-moved layer:** accepted. Very little bounce, and every part set by a hand that never moves a puppet by exactly the same amount twice.

Start with number 3.

---

## 2. Numbers from the real film

24 pictures a second shown, **on twos** (each photograph held two frames).

| | Real film | Smooth computer version | Accepted |
|---|---|---|---|
| New photographs a second | 11.7 | 17.4 | 10.8 to 11.4 |
| Unevenness of neighbouring steps | 36 % | far less | .31 |
| Completely frozen pictures | 0 % | up to 52 % in version 1 | 2 % |
| Flicker of the light | .29 | 0 | similar |
| A hand rests / moves | 4 to 14 pictures / 2 to 5 | | the same |

- A move is spread over many small poses: a rifle leaning over takes about 17 poses, a head turn 4 to 6.
- Nothing is ever completely still: while one acts, the others breathe, blink or shift a finger.
- No in-between frames on ones: fast actions become big steps, that is the charm.

---

## 3. The method

**Step 1, acting as smooth functions of time in seconds** (`film2.py`): `at` (keys: time, value, speed), `rise` (.50 s, lands on the beat), `turn` (.40 s), `ease`, `follow`. Actions land ON the measured beat, not on an even grid. Overshoot about 3 %. A small move the other way before a big one.

**Step 2, `handmade.py` turns it into photographs:**
- `clock(fr)`: one photograph every two frames. The one nearest a beat shows exactly the beat; the others are taken up to .36 frame early or late.
- `study()`: runs the scene once without a camera, looks at every head and adds lead-in, dip, follow-through, shoulders, ears, scarf, and closes the eyes through big turns.
- `nudge(value, slack, slip, uneven)`: a part stays where it is until the plan has moved it by `slack`; then it is set down with a small error `slip` and `uneven` step. This creates holds and steps.

| Part | slack | slip | uneven |
|---|---|---|---|
| place | .0045 | 0 | 0 |
| turn of the body | .012 | .003 | .07 |
| body lean | .011 | .0035 | .10 |
| head | .019 | .0040 | .08 |
| ears | .07 | .030 | .12 |
| tail | .026 | .011 | .12 |
| scarf | .06 | .025 | .12 |
| breath | .45 | .10 | 0 |
| fingers | .045 | .010 | .10 |
| things held | .004 (turn .011) | 0 | 0 |

- Blinks go in quarters (open, half, closed), 2 to 4 photographs in all.
- **Wool** shifts where a hand touched the puppet, very little (see `characters-and-fur.md`).
- **Lamps** differ by .7 % from photograph to photograph, never more than 1.6 %.
- Everything depends only on the frame number, so a stopped render continues with the same poses. Never use a random number that depends on order.

Feet on the ground get no slip: a sliding foot is the first thing people see.

---

## 4. Heads and eyes

Heads carry the acting. Measured on the real puppets:
- Nods and sways 0 to 6 degrees; deliberate turns 15 to 22, rarely over 25.
- A turn takes 4 to 6 pictures: one picture of 2 to 3 degrees the other way or slowly, middle steps of 6 to 8, one small one to arrive. **Never 30 degrees in one picture.**
- After it a hold of 5 to 20 pictures.
- Head dips a little through a turn. Shoulders follow with 25 to 50 % about 2 pictures later.
- The head pivots at the base of the neck, not in the middle of the skull. With the wrong pivot the chin slides through the collar.
- **Never two heads turning or blinking on the same picture.** Stagger by 2 to 5 pictures, in the order in which they notice something.
- Eyes close in big turns; not directly after waking up.
- Reactions: hit on the head: dip 6 to 10 degrees over two pictures, hold four, recover. One clear look is better than slow drifting.
- Look at a thing before touching it: the head goes about two pictures before the body or the hand.

---

## 5. Bodies, breath, bounce

The person dislikes bouncing. Final values against the rejected ones: body bob .3 % of the height (was 3.1), nod .03 rad (was .13), overshoot 3 % (was 7.7), rifle swing .08 (was .15), belly .03 (was .14).

- The beat lives in what they DO: a foot lands, a lump drops, a head turns, a rod goes down. Not in bodies pumping up and down.
- Breathing: slow and shallow, each at his own pace (`breath`, `alive`).
- Weight: before a step or a reach the body leans over the standing foot.
- A fat belly arrives after the body, once, small.

---

## 6. Walks

`GAIT` in `shots2.py`, one line per character. Every footfall is on a beat (the little one's on half beats as well).

| | normal | skinny | fat | small |
|---|---|---|---|---|
| idea | easy, rolls through the foot | parade ground, knees up, stiff back | waddles, whole weight over each foot | head down, hurries, two steps for one |
| share of the time a foot stands | .60 | .54 | .66 | .50 |
| lift | .050 | .195 | .036 | .090 |
| sideways sway | .020 | .008 | .050 | .012 |
| roll | .030 | .010 | .095 | .022 |
| feet out | .14 | .04 | .52 | -.06 |
| lean | .030 | -.045 | -.055 | .130 |
| tail | .10 | .05 | .17 | .13 |

- **The standing foot does not slide.** `gait()` moves the foot back at exactly the speed of the body. When the puppet marches on the spot, the ground must move.
- Heel lands, foot rolls flat, peels off from the toes; the sole's lowest point stays on the ground, it pivots on the ball.
- Hips are LOWEST just after landing and highest when passing the standing leg. The first walk had it the other way round and looked like jumping.
- Hips roll and turn, shoulders turn the other way, head stays level.
- Free arm swings against the leg of its side, own amount for each. What is carried moves a little with the shoulders (`carry`).
- Body direction = walking direction. A puppet that faces 68 degrees away from its path slips sideways.
- Do not march in perfect step: offsets of a picture or two.
- Trouser cloth, belt ends and tail follow late.

---

## 7. Arms, rifles, things carried

See `hands.md` for poses. For movement:
- The hand holds the thing for the whole move; thing and hand are never eased separately.
- Rod, spoon, pump: the action lands on the beat; the way back is slower.
- The arm goes in an arc with the elbow leading, small bulge only.
- One arm acts, the other rests. Both moving in mirror image looks mechanical.
- Heavy things start slowly and stop with a small settling.

---

## 8. Follow-through

Ears `-.10 x speed`, scarf `.16 x speed`, tail late, belt ends late, brim and tassels small. Clip all of them (a scarf at .45 rad): in a fast turn they otherwise fly out horizontally.

---

## 9. Mistakes, causes, fixes

| What was seen | Cause | Fix |
|---|---|---|
| Slide show | moves in one or two jumps, then frozen | spread over poses, small life in holds |
| Computer glide | smooth curves shown on ones | hand-moved layer, on twos |
| Too much bouncing | "groove" on every body | cut to a tenth, beat goes into the actions |
| Heads slide on the collar | pivot in the middle of the head | pivot at the neck base |
| All heads move together | same function for all | offsets, order of noticing |
| Wrist jumps .215 in one picture | pose switched instead of blended | blend with the elbow leading |
| Feet slide | body and foot had different speeds | `gait()` |
| Jumping walk | hips highest at landing | phase corrected |
| Footfalls after the beat | cycle counted from the wrong moment | landing = beat |
| Pump half a beat off | same | same |
| Sideways slip | body turned away from its path | turn the path |
| Fur boils | wool re-made each time | only where touched, tiny |
| Scene breaks at one frame | power of a negative number gives NaN | clamp before `** 1.9` |
| Blink directly after waking | automatic blink | suppress near existing lid moves |

---

## 10. Checking movement

- `./draft.sh` makes a hairless film in seconds: watch it with sound, more than once, before any fur.
- `smooth.py`: biggest step against the average, frozen share, unevenness. Aim: biggest step under about 4 times the average, frozen under 5 %, unevenness .25 to .4.
- `beatcheck.py`: do the actions land where the beats are?
- `strips.py`: one part over all pictures of a scene.
- `contact.py`: every picture of a scene in rows.
- Numbers only find faults. They never prove it looks right: say "the numbers match" and let the person watch it.
