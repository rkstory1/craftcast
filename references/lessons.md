# Lessons from the demo (First Trade, 20 Dec 2026)

## Real numbers (M2 Pro Mac mini, Blender 5.3, Eevee)

| Step | Time |
|---|---|
| build.py (whole scene, 3 characters, village, 26 shots, all baked) | about 2 s |
| a half-size still | about 0.5 s (the first one 7 s while shaders compile) |
| a full-size still, 16 samples | 1.1 to 1.5 s |
| full render, 814 frames, 1080x1920, 16 samples | 704 s (11.7 min), 0.86 s a frame (demo, 3 characters) |
| full render, 868 frames, second short (3 characters, glass bits, more two-shots) | 954 s (15.9 min), 1.1 s a frame |
| finish.py (captions, sting, mix, encode) | about 35 s |
| sound.py | about 4 s on its own, 45 s while a render runs |

So a 30 s short renders in about 10 minutes, well under the 20 minute target. 4K (`render.sh 200 16`) is about 4x.

Voice: 12 lines on eleven_v4 through the ElevenLabs connector, 291 credits (16 to 40 a line, 399 characters with tags, so 0.73 a character). The second short: 444 characters, 222 credits (0.5 a character), exactly the connector's estimate_only price.

## What went wrong, and the fix now in the code

- **Faces lit from behind.** With the sun behind the characters every close-up looked flat. The sun must come from
  the side the cameras look from (`world.json` sun az), plus a shadowless fill from the other side.
- **Grey shadows.** The blue sky lit the shadows blue-grey. The world shader now lights with a warm light and only
  the camera sees the blue gradient.
- **Cameras inside walls, counters and heads.** The camera now steps up and in until it is out of the blocks. It
  does not move around other characters, but build.py now WARNS for every shot where something sits between the
  lens and the face (a character, a fence, a hand), names it, and gives the shot number. Block so the cameras have
  room (the dad and son stand 2.5 m from the stall, the son steps in to plead), and check every shot still.
- **Two-shots cut people off in 9:16.** The two-shot now backs off until both fit the narrow frame; use a wider lens
  (32 to 35) and `yaw` to turn it instead of moving further away.
- **Focus on the middle of the head** made the face soft at f/1.4. Focus goes on the front of the face.
- **Tall grass right in front of the lens** filled the opening shot. build.py removes plants near the camera path.
- **A character between the camera and the joke.** The pat sequence first had the son turn to the dad, so every
  front camera saw the dad's back. Keep the person the joke happens to facing the camera's side.
- **One-word captions** ("ask.") read badly. The last word of a sentence now stays with its group.
- **Second short (independent test run), what it found and what is fixed:** align.py and transcribe.py disagreed on
  the folder (now voice/raw/ for Whisper, voice/NN.json for the aligned words); the cast gate could not build
  (now starter.py + est-timeline.py + `./bl tut turn/faces`); `setup.sh new` copied the demo's voices and files (now
  an empty template; the demo is `examples/first-trade`); the credit estimate was twice too high (now 0.5 a
  character); 4 of 29 shots were blocked and an OTS from an adult onto a kid was only a nose (now warnings); 0.2 s
  shots on neighbouring words (now warnings); custom props needed extra.py with no example (now in SKILL.md, plus
  inline sprites, fences and single blocks in world.json); the logo icon looked like a grass block (now a
  clapperboard); `./bl stills` deleted earlier rounds (now one folder per round).
- **flicker.py** flags fast lip sync on an ECU as a flash. Look at the frames before re-rendering anything.

## Still weak (next steps)

- Mouths only open and close (no shapes); the reference also squashes the whole head on big reactions.
- No ambient occlusion in the corners of the village; contact shadows under feet are soft.
- OTS shots barely show the near shoulder; the camera needs a "shoulder in frame" rule. Over a much taller
  character onto a kid it fails (build.py warns).
- The camera does not move itself around a blocker yet; the occlusion check only warns.
- The synthesized music is pleasant but plain; a licensed track of the user's own lifts it a lot.
