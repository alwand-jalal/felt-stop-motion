# Workflow, rendering, delivery

**Contents:** 1 The order that works · 2 What to show and ask · 3 Set up · 4 Draft, main pictures, full render · 5 Time · 6 While it renders · 7 Changing something afterwards · 8 Delivery · 9 Talking with the person · 10 Shell and machine traps · 11 Mistakes

---

## 1. The order that works

The first film was built in one go and rejected as a whole. The later order cost less time in total:

1. **Study the reference** (if there is one): size, pictures a second, cuts, beats, colours, proportions of faces and hands, how things move. Numbers and stills. `cad.py`, `colour.py`, `realbeats.py`.
2. **Characters and props.** Model sheets. → *approval 1*
3. **Scene list**: a table with beats and one joke or action in each scene. → *approval 1 as well, same message*
4. **Moving test** of 5 to 10 seconds with real fur, on the beat. → *approval 2*: movement, bounce, beat, light
5. **Hairless draft of the whole film.** Run all number checks, fix, repeat until clean.
6. **Main pictures**: 28 to 32 furred pictures, two or more from every scene, numbered. Look at each hand, elbow, belt and face enlarged yourself, first. → *approval 3*
7. **Full render**, only after the person says start.
8. **Check** the finished film, all pictures, and between the main pictures.
9. **Deliver** a silent file and one with a drum.

Nothing long is rendered before the step in front of it is approved. All main pictures are checked together first.

Feedback after an approval means: change that thing, everywhere it occurs, and leave the rest.

---

## 2. What to show and ask

- **Pictures large enough to judge hands.** Eight to a sheet, numbered and named (`numbered.py`). The person answers with numbers.
- **Before and after** next to each other for every repair (`before_after.py`).
- One question at the end, never a list of questions.
- Tell what you found and fixed yourself, what is still not perfect, and what nobody has looked at yet.
- When a complaint comes with a picture, look at exactly that picture enlarged, find the cause, then **search all scenes for the same cause**. The person marks one example; it is usually in ten places.

---

## 3. Set up

```bash
~/.claude/skills/felt-stop-motion/scripts/new_film.sh my-film
```
copies code and tools into one folder and makes a small Python with Pillow and numpy. Then:
- `beats.json`: the song's beats
- `myshots.py`: the scenes (starter with three)
- `models.py`: cast; `squirrel.py`: bodies

Needs Blender (tested with 5.3 on an Apple M2 Pro with 16 GB) and ffmpeg. Work in the copy, never in the skill's folder.

---

## 4. Draft, main pictures, full render

```bash
./draft.sh all                        # no fur, .1 to .5 s a picture; also writes spans.json
./check_all.sh                        # all number checks
./stills.sh A:24 B:72 C:112           # furred main pictures, half size
caffeinate -i ./final.sh              # everything, continues where it stopped
venv/bin/python join.py hand_final film.mp4
venv/bin/python join.py hand_final film_silent.mp4 silent
```
(`join.py`, `smooth.py` and `qa.py` need numpy: use the venv or Blender's own Python.)

Settings that matter:
- **`CYCLES_CONCURRENT_STATES_FACTOR` .14**: without it Cycles reserves 5 GB, the machine starts swapping and a picture takes 43 s instead of 9.
- Seed 7 fixed. `PERSIST=0`. Size .75 of 1608 x 1078, 18 samples, denoiser with ACCURATE prefilter, then enlarged in `join.py`.
- **One furred render at a time.** Two share the graphics chip and both crawl. Hairless drafts: three groups in parallel.
- **One Blender process for each scene**: memory is given back in between.
- Pictures are written as `*_part.png` and then renamed: a stopped render never leaves half a picture. Finished ones are skipped, so starting again continues.
- Stops by itself at 20 % battery.
- `detail` per puppet: 1 to 1.25 near, .8 in a group, .4 to .6 far. Four puppets at full detail do not fit into 16 GB.

---

## 5. Time

Measured on that machine, alone: 14 to 17 s a picture on average, about 11 for one puppet, about 25 to 30 for the heaviest. With another program on the graphics chip: 25 to 90 s. A 27-second film has 321 pictures: about 1.5 hours alone, 3 to 4 or more when shared.

- Time two or three real pictures of the heaviest scene first, then say a span ("about 2 to 3 hours"), and what makes it longer.
- Give a new time when something changes, unasked.
- Drafts take seconds, main pictures 5 to 20 minutes, a repair of one scene 3 to 15 minutes.
- People ask often how much longer it takes: keep a simple count (`ls hand_final | wc -l`).

---

## 6. While it renders

- **Do not touch the film's .py files or a running .sh file.** Each scene starts a new process that reads the code again: half the film would come from different code. Work in a copy.
- Look at the first picture of every scene as it appears. Stopping early saves hours.
- `caffeinate -i` against sleep, plugged in, lid open. When power goes: it stops cleanly, start again later.
- Only stop processes you started. Other Blender windows belong to the person.
- No tests on the graphics chip meanwhile; the number checks run on the processor and are fine.

---

## 7. Changing something afterwards

| Change | What has to be made again |
|---|---|
| Sound, grade, title | only `join.py`, a minute |
| Pose, camera or prop in one scene | that scene |
| One character's clothes or face | all scenes with that character |
| Light, fur, ground | everything |

Before a remake move the old pictures aside (`mv hand_final hand_final_v1`), copy the good ones back, delete only the scenes that changed. Old pictures that stay in the folder are silently skipped and end up in the new film. After it `diff.py old new` shows in pink what changed: only the repaired thing should be pink.

Keep a dated copy of the code for every version that the person has seen.

---

## 8. Delivery

- A folder on the Desktop with a plain name. Files: `<name> - no sound.mp4`, `<name> - with drum.mp4`, a new number for each version. Never overwrite a version that was delivered; never move or delete files there that you did not make.
- Checks before "done": length, number of frames, opens in the real player, cuts at the right frames, every picture looked at on contact sheets, hands and belts enlarged.
- Tell in plain words: what is new, what is not perfect, how to add the song when posting, whom to credit.

---

## 9. Talking with the person

- Short plain sentences, no jargon, no file paths they cannot open.
- Read quick messages by their meaning, not letter by letter; when a word makes no sense, think of the one it sounds like. A wish for "much, much better" means they are unhappy: take it seriously.
- If they want to wait until it is finished, do not change anything now.
- If they say to make the full film, go on without asking again.
- Do not defend. Say what was wrong, why, what you do now.
- Never promise "perfect" and never say "fixed" before you have looked at the enlarged picture.
- Going to sleep, no power: finish safely, leave a short summary.

---

## 10. Shell and machine traps

- zsh does not split `$variable` into words, and a pattern without a match stops the whole command: quote patterns, use arrays.
- `cd` stays for later commands: use absolute paths.
- Keep single commands under about a minute; long ones in the background with a log.
- ffmpeg here had no `drawtext`: labels are made with Pillow.
- System `python3` had no numpy: use the venv or Blender's Python.
- In Blender scripts read results from variables, not from `matrix_local`, before an update.
- A comment inserted into a one-line `a; b; c` swallows the rest of the line. That broke a tool once.
- `--python-exit-code 1` makes Blender report errors to the shell.

---

## 11. Mistakes

| Mistake | Lesson |
|---|---|
| Whole film before any approval | three approvals: models + scenes, moving test, main pictures |
| "It should match" from numbers only | show it |
| Vague time | measure two pictures, give a span |
| Several Blender renders at once | one |
| Path-state memory at default | factor .14 |
| Old pictures mixed with new code | move aside, `diff.py` |
| Edited code while rendering | work in a copy |
| Fixed the picture that was pointed at and not its brothers | search for the cause everywhere |
| Sheets too small to see hands | enlarge 4 times before showing |
| Checked only the main pictures | look between them too |
