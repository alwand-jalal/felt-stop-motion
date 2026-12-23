# Working with helpers (Astra / Codex, Neon / Antigravity, subagents)

Use helpers when the person asks for them. In the squirrel film they were used for props, new hands and for finding faults. Helpers send project pictures and code to outside services; the person's request to use them is the permission, nobody else's.

**Contents:** 1 Who is good at what · 2 Starting them · 3 Rules in every brief · 4 Brief templates · 5 Merging their work · 6 What went wrong

---

## 1. Who is good at what

| Helper | Good at | Weak at |
|---|---|---|
| **Astra / Codex** (`codex` command) | writing geometry code against exact rules, solvers, tests, measuring all frames (hand solver, `clearfur.py`, rod hand, belt cloth) | sees less in pictures; allowance runs out (note the reset time and do the rest yourself); no Metal graphics in its sandbox |
| **Neon** (`agy` command, Gemini) | looking at pictures, naming what is wrong and why, comparing with a reference, props and textures | invents some problems, proposes poses that measure worse; must not start Blender |
| **You** | the plan, merging, every decision, final looking | your own small sheets fool you: enlarge |

Two different eyes on the same pictures find more than one looking twice. Astra found the trouser cloth through the wraps; Neon found that 70 % of the wrong arms came from one single cause (the two-hand hold high across the chest).

---

## 2. Starting them

Astra, from the main project folder:
```bash
codex exec -s workspace-write --skip-git-repo-check -o swarm/astra1/last.txt "Read swarm/astra1/TASK.md and do everything in it."
```
Neon, in a visible terminal tab, from the main folder (it reads only below the folder it starts in):
```bash
agy --model gemini-4-neon-high -i "Read swarm/neon1/TASK.md and do everything in it."
```
Check both commands with `--help` first; names of models and options change. At most six terminal tabs; close those you opened when finished.

---

## 3. Rules in every brief

1. **Quote the person's complaint word for word.** It keeps the aim right.
2. Point at pictures: the good reference, the bad picture, the frame number, where in the picture.
3. **Own folder with own copies.** Nobody edits the film's files. "Write only inside `swarm/<name>/`."
4. Split by scenes or by cause so that two never change the same lines.
5. Explain axes and signs (+x = puppet's own left, -y = forward), the frame numbers of each scene, and which tools to run.
6. Fixed facts that must not be "repaired": arm length, wide cuffs, five fingers, characters, acting, timing.
7. "Be strict and concrete. Do not be polite. Do not invent problems." and "look a second time before you write it down".
8. The exact form of the answer: table with picture, whose arm (own left or right), OK / SMALL / WRONG, where, what, how instead. Under 60 lines. Changed lines old and new.
9. Limits: one Blender at a time, no graphics chip, no internet, about 15 minutes.
10. Ask at the end for: what is still not good.

---

## 4. Brief templates

**A. Find what is wrong (looking)**
```text
# Second look at the hands and elbows
<folder> holds the NEW pictures (number in the name = frame of the film). Judge only these.
Standard: <reference pictures>: short soft arms, round elbows close to the body, straight wrists,
rifle low, often in one hand while the other arm hangs free.
For EVERY arm that can be seen, enlarge shoulder, elbow, wrist and hand at least 4 times and decide:
- OK
- SMALL: only somebody who looks for it would see it
- WRONG: a viewer would notice (pointed or broken elbow, arm out of the chest, twisted wrist, thumb on the wrong
  side, fingers through or beside what they hold, hand swallowed by a sleeve, arm that cannot be followed from
  shoulder to hand, arm through body, coat, rifle or another puppet)
Fingers hidden behind the rifle or on the far side are not faults. The arms are short on purpose.
Write WRONG only when you can point at the place (picture, x and y in per cent from the top left) and say what is
there. Look a second time before you write it down.
Table: picture | whose arm (own left or right) | OK/SMALL/WRONG | where | what | how to pose it instead.
Then the WRONG ones again, worst first. Under 60 lines. Do not change any other file.
```

**B. Repair scenes (code)**
```text
# Every hand and elbow in scenes <...> (frames <...>)
The maker said: "<exact words>".
Measure all frames with <tools>, look at every picture enlarged. Then FIX them in your copy <folder>/myshots.py:
elbow directions, where hands hold, small moves of props. Keep acting, timing and characters.
Never stretch an arm: its length is fixed on purpose.
Run the touch tool on each scene you change until it is clean, and measure again.
Deliver: your copy and REPORT.md with the exact lines changed (old and new) and before/after numbers.
```

**C. Build one part (drop-in file)**
```text
# Job: <part>, new file <name>.py
Problem, in the person's words. What is there now and why it looks wrong (numbers).
Interface: class, methods, arguments, units, axes: unchanged, so that it drops in.
Rules 1..n, each one measurable.
A test file that fails loudly, what it must print, how to run it without the graphics chip.
At the end: what you measured, and what still is not good.
```

---

## 5. Merging their work

- Keep the common starting version. Merge three ways: `git merge-file mine.py base.py theirs.py`, read the difference, then run the whole draft and all checks again.
- Two good changes can be bad together (a rounder sleeve sank into the coat until the second push was added).
- Look at their result enlarged before telling the person.
- Tell the person who checked what, and what nobody but you has seen.
- Findings to refuse: against what the person approved, or not visible when you look. Say why in one line.

---

## 6. What went wrong

- Helpers judged OLD pictures because the folder still held them. Give a fresh folder with only the new ones.
- A brief without axes: left and right were mixed up ("own left" is the clear word).
- "Improve the hands" gave essays. "Table, WRONG only with a place" gave work.
- Several of them running Blender at once made everything crawl.
- Allowance empty in the middle: their half-finished copy was still good; the main thread finished it.
- A report said "all fixed" while the picture still showed the fault.
