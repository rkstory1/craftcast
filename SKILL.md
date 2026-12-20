---
name: craftcast
description: Make blocky village comedy Shorts in the style of the big "villager news" channels (cuboid villagers with long noses, unibrows and expressive faces, a sunny pixel-textured village, shallow depth of field, a cut every 1 to 1.5 seconds, close-ups, multi-voice dialogue, a punch line and a logo sting), rendered in real Blender with Eevee from Python, from an idea to a finished 1080x1920 MP4 with captions and sound. Every texture, model, font and sound is our own or free (Pixelify Sans, OFL); never Mojang assets or the Minecraft font. Guides the user step by step and waits at every gate - install, pitch, script (25 to 45 s), cast, voices (ElevenLabs connector or API, estimate first), world stills, shots with contact sheets, sound, render, package. Use it whenever the user asks for a craftcast short, a villager comedy Short, Minecraft-style or blocky village animation with talking villagers, "Villager News" or Element Animation style Shorts, or a blocky 3D comedy skit made with Claude.
---

# craftcast: blocky village comedy Shorts, from idea to upload

craftcast makes 25 to 45 second vertical comedy skits with blocky villagers: a dad and his kid, a fussy trader, a
grumpy guard. Two or three characters talk in quick lines, the camera cuts every second or so, mostly close-ups of
faces that react (brows jump, eyes dart, mouths drop), then a punch line, a beat, and a small logo sting.

Everything is built in code in real Blender (Eevee) on the user's computer: the characters, the village, the faces,
the camera, the lip sync. No video model, no image generator, no paid kit, no downloaded game assets. A 34 s short
renders in about 12 minutes at 1080x1920 on an M2 Pro Mac mini (measured: `references/lessons.md`).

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
3. Cast      cast.json, one still of each character                       gate: user OKs the cast
4. Voices    one voice per character, estimate first, then generate        gate: user OKs voices and cost
5. World     world.json, 3 or 4 stills of the place                       gate: user OKs the look
6. Shots     shots.json, one still per shot on a contact sheet            gate: user OKs the cut
7. Sound     synthesized music, birds, steps, bonks (sound.py)            gate: user OKs or brings their own music
8. Render    Eevee 1080x1920 24 fps (2160x3840 if asked), captions, sting, phone copy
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
   per shot. Show `~/craftcast-videos/000-demo/out/stills/sheet-01.jpg`.
4. Trouble: `bash SKILL/scripts/setup.sh doctor` renders one villager on its own.

## Step 1. Pitch (gate)

Read `references/story.md`. Offer 3 situations, each in two lines: who (2 or 3 characters, one of them a kid or a
fussy adult), what they want, how it goes wrong, the twist in the last line. Plus 3 titles for the one they like.
The comedy is in the reactions: plan at least four big face moments (shock, plead, smug, dazed). Ask which one.

## Step 2. Script (gate)

Write `script.md` from `templates/project/script.md`: every line is `### NN speaker` and a fenced block, one short
sentence or two, an ElevenLabs direction tag first (`[excited]`, `[whispering]`, `[annoyed]`, `[pleading]`,
`[deadpan]`, `[sighs]`). 12 to 16 lines, 60 to 90 words in all, so 25 to 45 s with the pauses. The punch line is the
last line and the shortest. Our own words always: when the user names a video to copy, take the beats, never the lines.
No long dashes. `./py script2tts.py` checks it and prints words, characters and the talk time. Show the script, ask.

## Step 3. Cast (gate)

`cast.json`: one entry per speaker (the name used in script.md). Every key is optional:

```
"dad": {"robe": "#7a5641", "robe_dark": "#5a3c2b", "belt": "#3a271b", "skin": "#c98e64", "skin_dark": "#b27852",
        "nose": "#b8784e", "brow": "#33200f", "eye": "#18b52a", "legs": "#4a3a30", "apron": null,
        "hat": null | "bucket" | "straw" | "cap" | "hood", "hat_col": "#2f7f86", "hat_band": "#5a3a22",
        "kid": false, "nose_len": 1.0, "scale": 1.0, "at": [x, y], "face_dir": 0}
```

`kid: true` makes the big-head child. `face_dir` is the compass way they face (0 = toward -Y, 180 = toward +Y).
Make each character read at a glance: different robe colour, a hat or an apron, a longer nose for the grump.
Show one still of each (`./bl build.py` then `./bl stills` at times when each is on screen), ask.

## Step 4. Voices (gate, costs credits)

1. Pick one voice per character with the ElevenLabs connector's `creative_list_voices` (search "kid", "old man",
   "grumpy"...), and write them in `project.json` "voices". Model `eleven_v4` (reads the tags).
2. Estimate first: `./py script2tts.py` prints characters (about 1 to 1.5 credits each on v4). Tell the user the
   number and wait for a yes.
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
   `./py transcribe.py voice/NN.mp3` for every line and `./py align.py`, then `./py timeline.py`. The comic timing
   lives in project.json "gaps": the pause BEFORE a line (a long one before the punch line, a negative one for an
   interruption). Play the timing back to the user as a list of lines with start times.

## Step 5. World (gate)

`world.json` builds the village from blocks (all textures painted by code, 16 px a block, Closest filtering):
`ground` radius, `hills`, `paths` [[x0, y0, x1, y1]], `houses` [{at, w, d, h, door, roof, wall}], `trees` [[x, y]],
`stall` {at, w, awning}, `lanterns` [[x, y]], `hay` [[x, y, z]], `scatter` {grass, flowers, clear: [[x0, y0, x1, y1]]}
(keep the acting area clear), `clouds`, `sun` {az, el, energy, fill}, `props` [{item, name, at, rot, until}].
Light the faces: the sun comes from the side the cameras look from (az is the compass way the light comes FROM;
in the demo the characters face +Y, so az 118). Render 3 or 4 stills: a wide, two close-ups, one low angle. Ask.

## Step 6. Shots (gate)

`shots.json` has two lists. Every time is a cue: seconds (`12.4`), or a spoken word `"5:five"` (line 5, the word
"five"), with an offset `"5:five-0.1"`.

- `"shots"`: one per cut. `kind` is `ecu` (eyes and nose), `cu` (face), `mcu` (head and chest), `ms`, `wide`,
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
Lip sync is automatic from the loudness of each line. Blinks, breathing and sway are automatic.

`./bl build.py` then `./bl shots` renders one still per shot onto contact sheets in `out/stills/`. Read every still
at full size and fix before showing: the camera inside a wall or a head, a face hidden behind another character,
feet floating or sunk, an item in the wrong hand, a face lit from behind. Then show the sheets, ask.

## Step 7. Sound (gate)

`./py sound.py` writes `out/mix.wav`: the voice, a light plucked-string loop ducked under it, wind and birds, and
the effects in project.json "sfx" (`[cue, kind, gain]`, kinds: step, steps (with an until cue), thud, bonk, crunch,
pop, whoosh, boing, chime, bling), plus a chime on the logo. All of it is synthesized, so nothing needs a licence.
If the user brings music, it must be theirs or licensed; never put paid library music in the skill.

## Step 8. Render

1. `bash render.sh` (1080x1920, 16 samples; `bash render.sh 200 16` for 2160x3840). Run it in the background: about
   0.9 s a frame on an M2 Pro, 12 min for 34 s. Time goes into `out/render-times.txt`.
2. `./py finish.py` burns the captions (2 to 4 words, Pixelify Sans, colour per speaker from project.json
   "captions", dark outline and shadow, centred low-middle, a small pop), adds the logo sting and the mix, and writes
   `out/final.mp4` and `out/phone.mp4`.
3. `./py flicker.py out/final.mp4` and look at the stills it flags. Watch the phone copy before calling it done.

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
| `blender/tut.py` | Turnarounds of the cast, a face sheet (neutral, brow up, angry, shock, blink, talking), the village in build stages |
| `scripts/setup.sh` | check, install, new, demo, doctor |
| `scripts/script2tts.py` | script.md to voice/voice-tts.json and voice/speakers.json, with the character count |
| `scripts/tts.py` | ElevenLabs API route (key from the environment only) |
| `scripts/pace.py` | Trims, levels and pitches each line |
| `scripts/transcribe.py`, `align.py` | Word times (faster-whisper) matched to the script words |
| `scripts/timeline.py`, `est-timeline.py` | Lines on a timeline with the comic gaps (est- works before any voice exists) |
| `scripts/sound.py` | The whole soundtrack, synthesized |
| `scripts/render.sh` | Renders every frame and times it |
| `scripts/finish.py` | Captions, logo sting, mix, final and phone copies |
| `scripts/flicker.py`, `sheet.sh` | Flicker check, contact sheets |
| `templates/project/` | The demo short, First Trade: copy it to start |
| `references/look.md` | The measured look of the genre and how craftcast gets it |
| `references/story.md` | How the skits are built, beat by beat |
| `references/lessons.md` | What went wrong on the demo and the real render times |
