# Checking: numbers first, eyes last

**Contents:** 1 Principle · 2 The checks and their limits · 3 The looking list · 4 Proving a check · 5 Which mistake each check would have caught · 6 Reporting

---

## 1. Principle

Numbers find faults in all 321 pictures in a minute. Eyes decide whether it looks right. Both are needed: every one of the person's complaints was invisible to the checks that existed at that moment, and each led to a new check.

Order: `draft.sh` → `check_all.sh` → fix → again → furred stills → enlarge → fix → show.

---

## 2. The checks and their limits

| Tool | Finds | Good | Look at it / wrong |
|---|---|---|---|
| `touch.py` | rifle in head, coat, leg; sleeve in coat; hand in coat or head | "clean" | any line; depth under .01 often invisible |
| `bones.py` + `bones_sum.py` | arm length, hand short of its target, wrist, flips | arm 1.00, no SHORT, no WRIST | SHORT over .012, WRIST over 50, jump over 25 degrees |
| `arms.py` + `arms_sum.py` | elbow angle, wrist, elbow in front of the chest, arm at the camera | open 70 to 170, wrist under 40, side over .6 | `cam` over .85 is only a hint: look |
| `cuffs.py` | dark hole at the wrist: sleeve end beside or wider than the shirt cuff | "clean" | slipped over .015, wider over .006 |
| `belts.py` + `belts_sum.py` | belt ends inside trousers | 0.00 covered | anything above |
| `holes.py` | trousers through the sash | under about 100 px | several hundred |
| `jump.py` | knot or ends jumping | ends move less than the leg | knot over .03, ends over .06 while the leg is still |
| `poke.py` | pouches and buckles inside sleeves | nothing under .045 | under .035: look |
| `pole_gap.py` | bar beside the fist | under .003 | |
| `smooth.py` | jerks, frozen parts | biggest step under 4 times the mean, frozen under 5 %, unevenness .25 to .4 | |
| `join.py` | drum and action against the beat | drum within 12 ms | |
| `cad.py` | new pictures a second, flicker; run on reference and ours | about 11 to 12 a second | |
| `colour.py` | brightness and colour | rows agree within .02 | |
| `test_hands.py -- --check` | the hand model alone: fingers through things, bone lengths, all shapes, bars, 3 puppets; run it after any change in `hands.py` | exit code 0, no `AssertionError` | fingers press on each other up to 4 mm, a thick bar up to 5 mm into the soft palm: both allowed |
| `test_clearfur.py` | hair inside cloth | `PASS`, every `->0` | "in the sleeve ends" is wrist wool against the inside of its own sleeve, not seen |
| `still_change.py` | fur flicker in still moments | mean under 1 | |
| `qa.py` | finished file: length, size, cuts, repeated pictures, contact sheets | no FAIL | WARN = look: quick grabs and falling lumps are "pops", two similar pictures hide a cut, firelight flickers. A hairless draft may FAIL "every pose changes" (holds without fur or lamps look identical) |
| `play.swift` | does the Mac's player open it | true | |

---

## 3. The looking list

For every furred main picture, enlarged:

1. **Each hand:** what does it hold? thumb where? palm where? fingers round it, not through or beside it?
2. **Each elbow:** round, low, near the ribs, on its own side? Can I follow the arm?
3. **Each wrist:** nearly straight? Cuff visible, no black hole?
4. **Belt:** knot and ends on top of the trousers? wraps closed? nothing stiff?
5. **Collar, cuffs, hems:** no fur through cloth?
6. **Pouches, strap:** on the coat, none missing?
7. **Rifle, pole, tools:** free of head, ear, tail, leg, neighbour? butt somewhere sensible?
8. **Faces:** eyes free, looking at something, lids straight, not all the same?
9. **Feet:** on the ground, not in it?
10. **Props:** standing on something? used by the right person?
11. **Neighbours:** tail over an arm, one puppet hiding another's hands?
12. **Story:** does one glance tell what is happening?

Then pictures between the main ones: middle of every fast move, every grab and release, every blink, first and last picture of each scene. `contact.py` for all pictures at small size, `strips.py` for one hand over time.

When you wrote "looks good", look again at the largest size. More than once a hand was called good at small size and rejected by the person at full size.

---

## 4. Proving a check

A checker that never complains may be blind. `touch.py` was blind three times:
1. it ran in "dry" mode and measured the puppets in their rest pose;
2. its limit was so mild that a rifle through a cheek passed;
3. it read the matrices of the previous picture.

So: `BREAK=1 blender -b --factory-startup --python touch.py -- A` puts old mistakes back on purpose. It must complain. For a new check: put the mistake back that led to it, see the check fail, then repair, then see it pass. Delete old result files first: an old "clean" was once read as a new one.

And measure what nobody measures: arm LENGTH was wrong by up to 2.59 times for two versions, while all other checks were clean.

---

## 5. Which mistake each check would have caught

| Complaint | Check that came from it |
|---|---|
| not on the beat | `realbeats.py`, drum in `join.py` |
| too much bouncing | body bob and overshoot in `smooth.py` |
| does not feel like stop-motion | `cad.py` |
| clothes mix with the fur | `test_clearfur.py` |
| arm comes out of the chest | sleeve inside coat in `touch.py`, `side` in `arms.py` |
| stretched arms | `bones.py` |
| bad elbows | `arms.py`, 4 times enlarged cut-outs |
| belt goes inside the legs | `belts.py`, `holes.py`, `jump.py` |

After a new complaint: find the cause, write the smallest check that would have found it, run it over the whole film, keep it.

---

## 6. Reporting

- Say what was checked and by whom: "numbers over all pictures, my eyes on 28 of them, helpers on 21".
- Say what was not: watching it moving with sound is the person's part.
- Say what a check cannot see.
- A helper's or tool's "WRONG" is a hint until you have seen it. Its "OK" is one too.
