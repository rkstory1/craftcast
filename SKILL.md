---
name: craftcast
description: Make blocky village comedy Shorts in the style of the big "villager news" channels (cuboid villagers with long noses, unibrows and expressive faces, a sunny pixel-textured village, shallow depth of field, a cut every 1 to 1.5 seconds, close-ups, multi-voice dialogue, a punch line and a logo sting), rendered in real Blender with Eevee from Python, from an idea to a finished 1080x1920 MP4 with captions and sound. Every texture, model, font and sound is our own or free (Pixelify Sans, OFL); never Mojang assets or the Minecraft font. Guides the user step by step and waits at every gate - install, pitch, script (25 to 45 s), cast, voices (ElevenLabs connector or API, estimate first), world stills, shots with contact sheets, sound, render, package. Use it whenever the user asks for a craftcast short, a villager comedy Short, Minecraft-style or blocky village animation with talking villagers, "Villager News" or Element Animation style Shorts, or a blocky 3D comedy skit made with Claude.
---

# craftcast: blocky village comedy Shorts, from idea to upload

craftcast makes 25 to 45 second vertical comedy skits with blocky villagers: a dad and his kid, a fussy trader, a
grumpy guard. Two or three characters talk in quick lines, the camera cuts every second or so, mostly close-ups of
faces that react (brows jump, eyes dart, mouths drop), then a punch line, a beat, and a small logo sting.

Everything is built in code in real Blender (Eevee) on the user's computer: the characters, the village, the faces,
the camera, the lip sync. No video model, no image generator, no paid kit, no downloaded game assets. A 35 s short
renders in about 28 minutes at 1080x1920 on an M2 Pro Mac mini (2.1 s a frame with the ray traced look, more
characters and effects cost more; measured: `references/lessons.md`). A whole short took 39 minutes from the first message to the final mp4.

Who does what: **you (Claude) run the pipeline; the user decides.** Never skip a gate. At each gate show the result,
ask one clear question, and wait. If the user says "do it all", merge the gates, but still record what each gate
would have shown, and still stop before spending voice credits unless they already said yes to the cost.

Talk in plain, friendly English. Many users have never used a terminal: explain each step in a sentence the first
time, and say what you are about to install or run before you do.

## The order

```
0. Setup     Blender, ffmpeg, Python packages, the pixel font            gate: user OKs the install
1. Pitch     the situation, who is in it, the twist, 3 titles             gate: user picks
2. Script    12 to 16 short lines, 25 to 45 s, punch line last             gate: user approves the script
3. Cast      cast.json, a turnaround and a face sheet (tut.py)              gate: user OKs the cast
4. Voices    one voice per character, estimate first, then generate        gate: user OKs voices and cost
5. World     world.json (+ extra.py for custom props), 3 or 4 stills       gate: user OKs the look
6. Shots     shots.json, one still per shot on a contact sheet            gate: user OKs the cut
7. Render    start it in the background right after the shots OK (about 30 min)
8. Sound     while it renders: synthesized music, birds, steps, bonks     gate: user OKs or brings their own music
   Finish    captions, sting, phone copy, flicker check
9. Package   title, description, hashtags, pinned comment                 gate: user uploads it themselves
```

Paths: `SKILL` = this skill's folder. Shorts live in `$CRAFTCAST_HOME` (default `~/craftcast-videos`), one folder
each, `NNN-short-name`. Commands run from the short's folder. `./py` is the skill's own Python, `./bl` runs Blender.

---

## Step 0. Setup (first time on a computer)

1. `bash SKILL/scripts/setup.sh check` and show the list.
2. If anything is missing, say what will be installed and why, ask, wait:
   - **Blender 4.2 or newer** (free, GPL) builds and renders every frame. Tested on Blender 5.3.
   - **ffmpeg** cuts, mixes and encodes audio and video.
   - **Python 3.9 to 3.13** with numpy, pillow and **faster-whisper** (finds when every word is spoken, offline).
   - **Pixelify Sans**, a free pixel font (SIL Open Font License) for the captions and the logo.
   Then `bash SKILL/scripts/setup.sh install`. On a Mac without Homebrew it prints the official command; that needs
   the user's password, so the user runs it. Linux prints the apt line. Windows: use WSL.
3. Prove it: `bash SKILL/scripts/setup.sh demo` builds the demo (First Trade, 34.9 s, 26 shots) and renders one still
   per shot. Show `~/craftcast-videos/000-demo/out/stills/latest/sheet-01.jpg`. The demo's own files (voices, cast,
   world, shots) live in `SKILL/examples/first-trade/`: read them as a worked example.
4. A new short: `bash SKILL/scripts/setup.sh new 002-short-name`. It starts EMPTY (a script template, empty
   cast.json, world.json and shots.json, no voices, the slug filled in); nothing of the demo comes with it.
5. Trouble: `bash SKILL/scripts/setup.sh doctor` renders one villager on its own.

## Step 1. Pitch (gate)

Read `references/story.md`. Offer 3 situations, each in two lines: who (2 or 3 characters, one of them a kid or a
fussy adult), what they want, how it goes wrong, the twist in the last line. Plus 3 titles for the one they like.
The comedy is in the reactions: plan at least four big face moments (shock, plead, smug, dazed). Ask which one.

## Step 2. Script (gate)

Write the short's `script.md` (the new folder has a template): every line is `### NN speaker` and a fenced block, one short
sentence or two, an ElevenLabs direction tag first (`[excited]`, `[whispering]`, `[annoyed]`, `[pleading]`,
`[deadpan]`, `[sighs]`). 12 to 16 lines, 60 to 90 words in all, so 25 to 45 s with the pauses. The punch line is the
last line and the shortest. Our own words always: when the user names a video to copy, take the beats, never the lines.
No long dashes. `./py script2tts.py` checks it and prints words, characters, the credit cost and the talk time.
Show the script, ask.

## Step 3. Cast (gate)

Nothing is built yet and no voice exists, so make starter files first:

```
./py starter.py         # cast.json (one villager per speaker), world.json (a starter village), shots.json (a starter cut)
./py est-timeline.py    # an ESTIMATED timeline.json from the script, 150 words a minute plus the gaps
./bl tut turn out/cast  # front, three quarter and side of the whole cast, side by side
./bl tut faces out/cast # one character's face sheet: neutral, brow up, angry, shock, blink, talking (WHO=name for others)
```

`./bl tut` writes PNGs and a contact sheet in the folder you give it. starter.py only fills empty files, so it never
overwrites work; mouths flap on the estimated words until real voices exist. Then edit `cast.json` and run the two
`tut` lines again. One entry per speaker (the name used in script.md). Every key is optional:

```
"dad": {"robe": "#7a5641", "robe_dark": "#5a3c2b", "belt": "#3a271b", "skin": "#c98e64", "skin_dark": "#b27852",
        "nose": "#b8784e", "brow": "#33200f", "eye": "#18b52a", "legs": "#4a3a30", "apron": null,
        "hat": null | "bucket" | "straw" | "cap" | "hood", "hat_col": "#2f7f86", "hat_band": "#5a3a22",
        "kid": false, "nose_len": 1.0, "scale": 1.0, "at": [x, y], "face_dir": 0}
```

`kid: true` makes the big-head child. `face_dir` is the compass way they face (0 = toward -Y, 180 = toward +Y).
Make each character read at a glance: different robe colour, a hat or an apron, a longer nose for the grump.
Show the turnaround and the face sheet, ask.

## Step 4. Voices (gate, costs credits)

1. Pick one voice per character with the ElevenLabs connector's `creative_list_voices` (search "kid", "old man",
   "grumpy"...), and write them in `project.json` "voices". Model `eleven_v4` (reads the tags).
2. Estimate first: `./py script2tts.py` prints the credits (about 0.5 a character of the prompt, the tag included;
   one short was estimated at 222 and charged 222, the demo cost 0.73 a character, so it also prints an upper bound). The connector's `creative_generate_speech` with `estimate_only` gives the
   exact price of one line for free (it leaves an empty node on the flow). The connector cannot read the credit
   balance (`account_get_usage` needs a permission it does not have), so ask the user to check theirs. Tell the user
   the number and wait for a yes.
3. Generate, one line per call:
   - **With the ElevenLabs connector** (no key needed): `creative_create_flow` once, then `creative_generate_speech`
     per line with that flow_id, the voice_id, model `eleven_v4`, `generations_count: 1`. Never call it twice for the
     same line to retry: it charges again. Check `creative_get_flow_run_status` once, then download each result's
     `download_url` with curl into `voice/orig/NN.mp3`. Write the flow id, every session id and the credits per line
     into `voice/sessions.txt`.
   - **With an API key**: the user exports `ELEVENLABS_API_KEY` in their own terminal (never in a file), then
     `./py tts.py`.
   - **Their own voices**: record each line as `voice/orig/NN.mp3`.
4. `./py pace.py` (trim and level; per-character `pitch` in project.json if a kid voice needs to be higher), then
   `./py transcribe.py voice/[0-9][0-9].mp3` (all lines in ONE call; it writes `voice/raw/NN.json`; the first run
   ever downloads the Whisper model, about 4 minutes), `./py align.py` (script spelling with Whisper's times, into
   `voice/NN.json`), then `./py timeline.py`. The comic timing
   lives in project.json "gaps": the pause BEFORE a line (a long one before the punch line, a negative one for an
   interruption). Play the timing back to the user as a list of lines with start times.

## Step 5. World (gate)

`world.json` builds the village from blocks (all textures painted by code, 16 px a block, Closest filtering):
`ground` radius, `hills`, `paths` [[x0, y0, x1, y1]], `houses` [{at, w, d, h, door, roof, wall}], `trees` [[x, y]],
`stall` {at, w, awning}, `fences` [[x0, y0, x1, y1]] (posts and rails along a line, low enough to talk over),
`lanterns` [[x, y]], `torches` [[x, y, z, face]] (a glowing torch on the wall block at x, y, z, sticking out to S N W
or E), `plants` [[x, y, kind]] (poppy, dandelion or tallgrass placed by hand: dress the ground near the cameras),
`hay` [[x, y, z]], `blocks` [[x, y, z, type]] (any single block), `scatter` {grass, flowers,
clear: [[x0, y0, x1, y1]]} (keep the acting area clear), `clouds` (how cloudy the blocky cloud layer is, 0 to 40), `sun` {az, el, energy, fill},
`props` [{name, item or sprite, px, at, rot, until}]. Block types: grass, dirt, path, planks, dark_planks, log,
cobble, stone_bricks, leaves, hay, glass, farmland, wool_red, wool_white, wool_yellow, wool_blue (`BLOCKS` in cc.py); roof and wall take the same.
Items: emerald, rod, shovel, apple, bread, ball, sword, or an inline pixel sprite
`"sprite": [["..RR..", ".RRRR."], {"R": "#d8322a"}]` (rows of letters and a palette, `.` is empty). Acts `hold`
take the same `sprite` and `px` (metres per pixel, about 0.04).
Light the faces: the sun comes from the side the cameras look from (az is the compass way the light comes FROM;
in the demo the characters face +Y, so az 118). `./bl build.py` then `./bl stills 0.5 4.2 9.0 ...` renders 3 or 4
stills: a wide, two close-ups, one low angle. `./bl tut world out/world` shows the village in build stages. Ask.

**Anything the files cannot say goes in `extra.py`** in the short's folder: build.py runs it at the end with `S`
(story, cues: `S.t("1:this")` is the seconds of a word, `S.times()` every frame's time), `W` (the world), `CAM` and
`cc` (the engine). A window that breaks on a word, from the independent test short:

```python
HOLE = (['..gg..', '.gKKg.', 'gKKKKg', '.gKKg.', '..gg..'], {'K': '#1c1612', 'g': '#e8f6ff'})
CRASH = S.t('1:this') + 0.28
hole = cc.item('hole', HOLE, px=1 / 16); hole.location = (2.5, 2.965, 2.5)
for o in [hole] + list(hole.children_recursive):          # hidden until the crash
    if o.type == 'MESH': cc.bake(o, 'hide_render', S.times() < CRASH, constant=True)
cc.burst(S, CRASH, cc.Vector((2.5, 2.85, 2.5)), n=16, cols=('#d8f0ff', '#a9d6ee', '#ffffff'), size=.07, speed=2.6, life=1.4)
```

Other useful calls: `cc.item(name, sprite, px)` (any pixel sprite as a 3D object), `cc.bake(obj, 'location', values)`
(any property per frame), `cc.burst(...)` (flying bits), `cc.shake(S, cue, dur, amp)`, `cc.CHARS[name]` (a
character, `.hold(cue, item, hand, until)`).

## Step 6. Shots (gate)

`shots.json` has two lists. Every time is a cue: seconds (`12.4`), or a spoken word `"5:five"` (line 5, the word
"five"), with an offset `"5:five-0.1"`.

- `"shots"`: one per cut. `kind` is `ecu` (the whole face), `cu` (head and collar), `mcu` (head and chest), `ms`, `wide`,
  `low`, `high`, `ots` (over `over`'s shoulder onto `who`) or `two` (`who` and `and` together). `ang` = degrees
  around the subject (0 = in front), `dist`, `up`, `drop`, `lens`, `fstop`, `push` (how much closer by the end),
  `shake` (handheld 0 to 1), `focus` (who is sharp), `yaw` (turns a two-shot). Cut on the word, 1 to 1.5 s a shot,
  close-ups for most of the reactions, a wide first and a wide for the punch line.
- `"acts"`: what people do. `{"at": cue, "who": name, ...}` with any of: `face` (neutral happy grin angry annoyed
  shock sad plead smug sly dazed proud whisper), `arms` (folded down point raise cheer pat hold hold2 shrug present
  whisper wave fist), channels with a value or `[value, seconds, ease]` (`z`, `lean`, `squash`, `ht` head turn,
  `htilt`, `hnod`, `brow_up`, `brow_angry`, `eye_x`, `eye_y`, `lid`, `mouth`, `smile`, `rp`/`ro`/`lp`/`lo` arm
  angles, `rz` body turn), `walk_to: [x, y]` with `until`, `face_to: name`, `hold: item` with `sprite` (emerald,
  rod, shovel) and `until`, or `"fx": "burst"` (blocks fly) / `"fx": "shake"` (camera hit).
Lip sync is automatic from the loudness of each line. Blinks, breathing and sway are automatic (`"blinks": false`
in cast.json turns blinks off).

`ang` is measured from where the subject faces at the start of the shot, so it is easy to put the lens behind
someone else: check who stands on that side. The shot sizes use long lenses (55 to 60 mm), so the camera stands
3 to 4 m from a close-up: in a tight set (a kid in front of a counter) give `dist` in metres and a shorter `lens`
(for example `"dist": 1.6, "lens": 40`) instead of moving the camera into a wall. Two traps from the test runs: an `ots` over a much taller character
onto a kid shows only the adult's nose (use a `low` or a `cu` on the kid instead), and cues on neighbouring words
("watch" / "this") make shots of 0.2 s.

`./bl build.py` prints a check after building: every shot under 0.5 s, every `ots` over someone much taller, and
every shot where something (a character, a fence, a wall) sits between the lens and the face, with the shot number
and what is in the way. Fix those first. Then `./bl shots` renders one still per shot onto contact sheets. Each
`./bl stills` or `./bl shots` round goes to its own folder (`out/stills/01`, `02` ...; `out/stills/latest` is the
newest), so earlier rounds stay for comparison and for a tutorial. Read every still at full size and fix before
showing: the camera inside a wall or a head, a face hidden, a hand over a face, feet floating or sunk, an item in
the wrong hand, a face lit from behind. Then show the sheets, ask.

## Step 7. Render (start it as soon as the shots are OK)

`bash render.sh` in the background (1080x1920, 32 samples; `bash render.sh 200 32` for 2160x3840): about 2.1 s a
frame on an M2 Pro, about 28 minutes for 35 s. Time goes into `out/render-times.txt`. The render does not need the
sound, so do the sound gate while it runs.

## Step 8. Sound (gate, while the render runs)

`./py sound.py` writes `out/mix.wav`: the voice, a light plucked-string loop ducked under it, wind and birds, and
the effects in project.json "sfx" (`[cue, kind, gain]`, kinds: step, steps (with an until cue), thud, bonk, crunch,
pop, whoosh, boing, chime, bling), plus a chime on the logo. All of it is synthesized, so nothing needs a licence.
If the user brings music, it must be theirs or licensed; never put paid library music in the skill. sound.py takes
about 4 s on its own and 45 s while the render uses the CPU.

## Finish (after the render)

1. `./py finish.py` burns the captions (2 to 4 words, Pixelify Sans, colour per speaker from project.json
   "captions", dark outline and shadow, centred low-middle, a small pop), adds the logo sting and the mix, and writes
   `out/final.mp4` and `out/phone.mp4`. It also grades every frame to the reference look (deeper blacks, a
   touch more white, skin toward peach, a little less saturation elsewhere); `"grade": false` in project.json turns
   it off, `"grade": {"black": [.12, .07], "white": [.70, .75], "skin": 1, "sat": .84}` tunes it.
2. `./py flicker.py out/final.mp4` and look at the stills it flags. Watch the phone copy before calling it done.

## Step 9. Package (gate)

3 titles (under 60 characters, the situation not the punch line), a two-line description, 3 to 5 hashtags
(#shorts #animation and the topic), a pinned comment that asks a question about the twist. The user uploads.

## Rules that protect the channel

- **Original only.** Every texture, model and character is drawn by code in `blender/cc.py`. Never download or ship
  Mojang textures, skins, sounds, the Minecraft font or logo, or any other channel's logo or characters. Our own
  palette, our own logo (`project.json` "logo"), our own words.
- No keys, passwords or tokens in any file. The API key lives only in the user's terminal.
- Never retry a paid generation automatically. One call per line; if a call errors, check the flow before calling
  again.
- Stills before any render, and every still checked at full size.

## Files

| File | What it does |
|---|---|
| `blender/cc.py` | The engine: Story (cues), Track and bake (every channel baked per frame), pixel textures, Char (villager with animated face), World (voxel village), items, Camera (shot kinds, handheld, DOF, collision), effects |
| `blender/build.py` | Builds scene.blend from timeline.json, cast.json, world.json, shots.json (and an optional extra.py) |
| `blender/stills.py` | Renders stills at given seconds |
| `blender/tut.py` | The cast gate tool: `./bl tut turn DIR` (turnaround), `./bl tut faces DIR` (face sheet), `./bl tut world DIR` (the village in build stages) |
| `scripts/setup.sh` | check, install, new, demo, doctor |
| `scripts/script2tts.py` | script.md to voice/voice-tts.json and voice/speakers.json, with the credit estimate |
| `scripts/starter.py` | A first cast.json, world.json and shots.json from the speakers, so the cast gate can build |
| `scripts/tts.py` | ElevenLabs API route (key from the environment only) |
| `scripts/pace.py` | Trims, levels and pitches each line |
| `scripts/transcribe.py`, `align.py` | Word times (faster-whisper, into voice/raw/) matched to the script words (voice/NN.json) |
| `scripts/timeline.py`, `est-timeline.py` | Lines on a timeline with the comic gaps (est- works before any voice exists) |
| `scripts/sound.py` | The whole soundtrack, synthesized |
| `scripts/render.sh` | Renders every frame and times it |
| `scripts/finish.py` | Captions, logo sting, mix, final and phone copies |
| `scripts/flicker.py`, `sheet.sh` | Flicker check, contact sheets |
| `templates/project/` | The empty start of a new short (`setup.sh new`) |
| `examples/first-trade/` | The demo short with its voices and every file filled in (`setup.sh demo`) |
| `examples/extra-broken-window.py` | A full extra.py: a hole sprite that appears on a word plus flying glass |
| `references/look.md` | The measured look of the genre and how craftcast gets it |
| `references/story.md` | How the skits are built, beat by beat |
| `references/lessons.md` | What went wrong on the demo and the real render times |
