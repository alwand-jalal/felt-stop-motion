# Beat and sound

What went wrong here: the first film did not follow the beat at all, exact timing became one of the most important wishes, and a newly made tune was not wanted in place of the original song.

**Contents:** 1 Rules · 2 Measuring the beats · 3 Actions on beats · 4 Checking · 5 The song itself · 6 Players and formats · 7 Mistakes

---

## 1. Rules

1. **Measure every beat of the real song.** A steady count is not enough: this song's average is 89.6 a minute, but single beats sit up to 70 ms away from it. Film 1 followed the even count and felt off.
2. **Something obvious happens on every beat**: a foot, a head, a lump, a rod. Drifting slowly while music plays feels off the beat, even when the numbers are perfect.
3. **The landing is on the beat**, not the start of the move.
4. **Cuts sit on a beat or just before one.**
5. **Never claim "it matches" from numbers.** You cannot hear it. Say what you measured and let the person watch and listen.

---

## 2. Measuring the beats

```bash
ffmpeg -i song.m4a -ac 1 -ar 22050 song.wav
python bpm.py song.wav                              # first guess of the tempo
ffmpeg -i song.m4a -ac 1 -ar 22050 -f f32le song.f32
python beat_drift.py song.f32 89.6 .07 26.75        # does it drift from an even count?
python realbeats.py song.f32 26.75 beats.json 89.6  # every real beat -> beats.json
```
`beats.json` holds `heard`: the times in seconds. The scenes use them as `HEARD[0]`, `HEARD[1]` ... Put a click on each and let the person listen once if there is any doubt (half or double tempo is the usual error).

No song yet? Choose a tempo (85 to 100 a minute works well for this style), write an even `beats.json`, and make a drum track. With 12 pictures a second a beat at 90 a minute is 8 pictures: enough for a move and a rest.

---

## 3. Actions on beats

- Write the scene list as a table with beats first (`example-scenes.md`). One action for each beat, a rest after it.
- `rise(t, HEARD[i])` and `turn(t, HEARD[i], a, b)` end ON the beat. For a tap or a drop use the last picture before contact, contact on the beat.
- `handmade.clock` makes the photograph nearest a beat show the landing exactly. All others wander a little.
- Quick grabs: easing made one 90 ms late, because an eased move seems to arrive before it ends. For hard hits use a short arrival.
- Several people: main action on the beat, others half a beat or a few pictures later. Everybody at once looks like dancing robots.
- The joke lands on the last beat of a scene, then a short rest, then the cut.

---

## 4. Checking

- `join.py <pictures> <out.mp4>`: adds a drum exactly on the measured beats and prints how far each hit is from the picture. Aim: drum within 12 ms, actions within one photograph.
- `beatcheck.py`: reads the movement curves of the wall scene; copy the idea for your own scenes.
- `check_the_beat.html`: plays the reference and our film side by side with one sound track, so the person can judge on the draft. Serve the folder with a small local server or open the file; test it first, and close it afterwards. Once a page was left open that did not play.
- Ask for the beat verdict **on the hairless draft**, before hours of rendering.

---

## 5. The song itself

- A commercial recording is not copied into the film, even when the person has the file and promises credit: credit is not permission. Say it once, briefly, and give the way that works: **deliver a silent film and use the app's own "Use audio"** from the original post or its music library. Because every beat was measured, it lines up. The person may add the sound themselves.
- Never print lyrics.
- Credit the artist whose style you follow, and remind the person to do so when posting.
- Offer a second file with a drum so that something can be heard. `music.py` writes an original march (its own melody, exact tempo). Nobody asked for the march: a replacement tune was a disappointment. The plain drum was fine.
- For a new film with free or own music: `join.py` with that sound added by ffmpeg.

---

## 6. Players and formats

- Downloads are often VP9 inside mp4: QuickTime shows nothing. Make an H.264 copy and keep the original.
- Deliver H.264, yuv420p, 24 frames a second, `+faststart`.
- `swift play.swift film.mp4` asks the Mac's own player whether it opens the file. Do this for every file before saying "done".

---

## 7. Mistakes

| Mistake | Lesson |
|---|---|
| Said it matched because the grid matched | the person hears it, you do not |
| Even beat grid | measure each beat |
| Slow drifting actions | one clear action on each beat |
| New music instead of what was asked | explain why the song cannot be copied, give the "Use audio" way, silent file first |
| Bouncing bodies to show the beat | actions show the beat |
| Dead test page | test, then tell how to open it, then close it |
| File that does not open | test with the real player |
