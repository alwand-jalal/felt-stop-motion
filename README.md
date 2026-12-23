# Felt stop-motion

A [Claude](https://claude.com/claude-code) skill that makes films which look like real needle-felted puppets, photographed one picture at a time. Everything is built and rendered with code in Blender.

![Pictures from the finished squirrel film](assets/examples/finished_film_a.jpg)

It comes from one finished 27-second film: Kurdish Peshmerga squirrels in the mountains, with every action on the beat of a song.

![The six squirrels](assets/examples/cast.jpg)

## What is inside

- **Guides** (`references/`): hands, clothes, fur, movement, light, beat, rendering and checking, each with the mistakes we made, why they happened and how they were fixed. Hands and clothes are the longest.
- **Working code** (`scripts/film/`): the squirrels, their hands and clothes, props, landscape and 14 finished scenes.
- **Checks** (`scripts/tools/`): find stretched arms, belts inside legs, sleeves inside coats and more, before the long render.
- **Pictures** (`assets/examples/`): what good looks like, and before/after pictures.

## Install

```bash
git clone https://github.com/alwand-jalal/felt-stop-motion ~/.claude/skills/felt-stop-motion
```

Then ask Claude for a felt stop-motion film, or type `/felt-stop-motion`.

## Try it without Claude

```bash
~/.claude/skills/felt-stop-motion/scripts/new_film.sh my-film
cd my-film && ./draft.sh all
```

This makes quick drafts, without fur, of three small starter scenes. `./stills.sh A:24` makes one finished picture.

## Needs

- Blender 5 (tested with 5.3), ffmpeg and Python 3
- Tested only on a Mac with an M2 Pro chip and 16 GB of memory. On another computer, change `METAL` in `film.py` and `models.py`.

## Good to know

- There is no commercial song in here. `scripts/extras/music.py` makes an original march.
- If you follow the style of a real artist, credit them.

## License

[MIT](LICENSE)
