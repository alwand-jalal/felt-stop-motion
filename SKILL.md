---
name: felt-stop-motion
description: Makes needle-felted stop-motion puppet films in Blender, in the style of real felt puppets and "Shaun the Sheep" kind of animation - woolly animals in sewn clothes on a miniature set, moved by hand at 12 pictures a second, with every action on the beat of a song. Holds the complete working code (puppets, hands, clothes, belts, fur, walks, light, rifles, flags, checks, renderer) plus every mistake and fix from a finished 27-second film, with hands and clothes in most detail. Use this skill whenever the person wants a stop-motion, claymation-like, felt, wool, plush or puppet film or picture, another film like the squirrel film, squirrels or other animals as handmade puppets, a recreation of a felt or stop-motion reel, or wants to fix hands, elbows, clothes, belts, fur, walking or beat timing in such a film, even if they do not say "stop-motion".
---

# Felt stop-motion films

A finished method for films that look like real needle-felted puppets, photographed one picture at a time. It comes from a film that took four versions. The person rejected the characters, the beat, the bouncing, the fur, the belts, the flag and, six times, the hands. Everything here is what finally worked and why.

**Start from the code, not from zero.** `scripts/` holds puppets, hands, clothes and tools that took days to get right. A new film is mostly a new cast, new scenes and new beats.

## Read before you work

| Before you ... | read |
|---|---|
| pose any hand or arm | **`references/hands.md`** all of it. Hands were the biggest problem by far |
| touch clothes, belts, flags, fabric | **`references/clothes.md`** |
| design characters, faces, fur | `references/characters-and-fur.md` |
| animate anything | `references/movement.md` |
| set light, camera, landscape, props | `references/look-and-set.md` |
| work with a song | `references/beat-and-sound.md` |
| plan, render, deliver, estimate time | `references/workflow-and-render.md` |
| say that something is right | `references/checking.md` |
| use Astra/Codex, Neon or other helpers | `references/helpers.md` |
| look for a file, function, axis, command | `references/code-map.md` |
| write a scene list | `references/example-scenes.md` |

Pictures of what good looks like: `assets/examples/` (`cast.jpg`, `faces.jpg`, `all_round.jpg`, `hand_shapes.jpg`, `hands_step1..3`, `belts_before_after.jpg`, `cuff_hole_before_after.jpg`, `main_pictures_1..4.jpg`, `finished_film_a/b.jpg`). Look at them before you start, and compare your own pictures with them.

## The order, with three approvals

1. **Understand.** What is the story, who are they, which song, how long, for which app? If there is a reference film, measure it: size, pictures a second, cuts, beats, colours, proportions of heads and hands.
2. **Set up:** `scripts/new_film.sh <folder>`, then `./draft.sh all` to see the starter film run. Work in that folder, never in the skill.
3. **Characters, props and scene list** → show model sheets and the table of scenes. **Approval 1.**
4. **Moving test**, 5 to 10 seconds with fur, on the beat → **Approval 2** (movement, light, beat).
5. **All scenes as a hairless draft**, `./check_all.sh`, fix, repeat until clean.
6. **28 to 32 main pictures with fur**, every scene. Enlarge every hand, elbow, belt and face yourself first, fix, then show them numbered → **Approval 3.**
7. **Full render** when the person says start: `caffeinate -i ./final.sh`.
8. **Check all pictures**, also between the main ones. Join. Test the file in the real player.
9. **Deliver** a silent file (for the app's own "Use audio") and one with a drum. Say what is still not perfect.

Why so strict: the first film skipped the approvals and was rejected as a whole after hours of rendering. A change to the characters means everything is made again; a change to one pose costs minutes when it is found in the draft.

## Golden rules

**Hands and arms**
1. An arm has one length. If it does not reach, move the prop, not the arm.
2. Wrist nearly straight. Elbow round, low, close to the ribs, on its own side, never in front of the chest.
3. Prefer a rifle or tool low in ONE hand with the other arm hanging. Two-handed holds across the chest caused most of the wrong arms.
4. Place a hand by what it touches (`take`, `fist`, `laps`, `on_front`), prop first. Never mirror a thumb.
5. Fat puppets cannot reach across their belly. Rest their hands on the sash.

**Clothes**
6. Everything is wound again for each picture and lies ON what is below it. Belts, knots and ends never go into legs. Test sitting first.
7. Fur never comes through cloth. Register every new garment in `clearfur.py`.
8. Heavy soft folds, piping, stitches, fringe. Nothing straight, nothing symmetric.

**Movement**
9. Soft continuous acting, photographed on twos, with the small unevenness of a hand (`handmade.py`).
10. Very little bouncing. The beat is shown by actions: a foot, a lump of sugar, a turning head.
11. Heads turn 15 to 22 degrees over 4 to 6 pictures. Never all together. Everybody walks differently and no foot slides.

**Beat**
12. Measure every real beat of the song. An even count drifts up to 70 ms and people feel it.
13. The commercial song is not copied into the film. The silent version is made to fit it.

**Honesty and checking**
14. Numbers find faults, only eyes approve. Look 4 times enlarged, with fur.
15. A check that says "clean" must first catch the old mistake (`BREAK=1`).
16. The person points at one example. Find the cause and repair it in every scene.
17. Never say "it matches" or "fixed" before you have looked at the finished picture.

**Rendering**
18. One furred render at a time. Never edit the code while it runs. Move old pictures aside before a remake.

## Quick start

```bash
~/.claude/skills/felt-stop-motion/scripts/new_film.sh my-film
```
```bash
cd my-film && ./draft.sh all && ./check_all.sh && ./stills.sh A:24 B:72 C:112
```

Then edit `beats.json` (beats), `models.py` and `squirrel.py` (cast), `myshots.py` (scenes: each needs its letter in `SCENE`, `CAMS` and `SPAN`). The 14 finished scenes in `shots2.py` can be borrowed: march with a flag, turban joke, moustache, tea and sugar, cleaning a rifle, feet, asleep on watch, salute, map.

Needs Blender 5 (tested with 5.3 on Apple M2 Pro, 16 GB) and ffmpeg. The code uses Apple's graphics chip (`METAL`); on another machine change `compute_device_type` in `film.py` and `models.py`.

## When the new film is different

- **Other animals:** same body, hands, clothes and tools; new head, ears, tail, wool colours (`characters-and-fur.md`, section 9).
- **Other clothes or culture:** collect real pictures first, respect the details, show the sheet (`clothes.md`, section 13).
- **Other place:** keep the warm lamp, macro lens, painted canvas and locked camera; change ground and backdrop (`look-and-set.md`, section 8).
- **No song:** choose 85 to 100 beats a minute and still build on beats.
- **One picture only:** steps 1 to 3, then `./stills.sh`. The hand and clothes rules are the same.
- **Real people, causes, flags, uniforms:** check facts, keep the jokes away from the cause.

## What the person cares about

Learned over four versions: real craft look rather than cartoon, full cheeks and different body shapes, real fur, humour with a straight face, exact beat, little bouncing, natural and different walks, bold colours on the flag, perfect hands and elbows, belts on top of the clothes. They want to see models and main pictures before long renders, short plain messages, honest times, and helpers (Neon, Astra) when they ask for them. When they ask for something to become many times better, they are unhappy: look at the exact picture, find the cause, repair it everywhere, and show before and after.

## Keep this skill growing

When a new film teaches something (a new mistake, a better hold, a new garment), add it to the matching guide as "what was seen, cause, fix", and copy improved code back into `scripts/film/`, tested with the starter film.
