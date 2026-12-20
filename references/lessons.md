# Lessons from the demo (First Trade, 20 Dec 2026)

## Real numbers (M2 Pro Mac mini, Blender 5.3, Eevee)

| Step | Time |
|---|---|
| build.py (whole scene, 3 characters, village, 26 shots, all baked) | about 2 s |
| a half-size still | about 0.5 s (the first one 7 s while shaders compile) |
| a full-size still, 16 samples | 1.1 to 1.5 s |
| full render, 814 frames, 1080x1920, 16 samples | 704 s (11.7 min), 0.86 s a frame |
| finish.py (captions, sting, mix, encode) | about 35 s |
| sound.py | about 4 s |

So a 30 s short renders in about 10 minutes, well under the 20 minute target. 4K (`render.sh 200 16`) is about 4x.

Voice: 12 lines on eleven_v4 through the ElevenLabs connector, 291 credits (16 to 40 a line, about 1.4 a character).

## What went wrong, and the fix now in the code

- **Faces lit from behind.** With the sun behind the characters every close-up looked flat. The sun must come from
  the side the cameras look from (`world.json` sun az), plus a shadowless fill from the other side.
- **Grey shadows.** The blue sky lit the shadows blue-grey. The world shader now lights with a warm light and only
  the camera sees the blue gradient.
- **Cameras inside walls, counters and heads.** The camera now steps up and in until it is out of the blocks. It
  does not avoid other characters: block so the cameras have room (the dad and son stand 2.5 m from the stall, the
  son steps in to plead), and check every shot still.
- **Two-shots cut people off in 9:16.** The two-shot now backs off until both fit the narrow frame; use a wider lens
  (32 to 35) and `yaw` to turn it instead of moving further away.
- **Focus on the middle of the head** made the face soft at f/1.4. Focus goes on the front of the face.
- **Tall grass right in front of the lens** filled the opening shot. build.py removes plants near the camera path.
- **A character between the camera and the joke.** The pat sequence first had the son turn to the dad, so every
  front camera saw the dad's back. Keep the person the joke happens to facing the camera's side.
- **One-word captions** ("ask.") read badly. The last word of a sentence now stays with its group.
- **flicker.py** flags fast lip sync on an ECU as a flash. Look at the frames before re-rendering anything.

## Still weak (next steps)

- Mouths only open and close (no shapes); the reference also squashes the whole head on big reactions.
- No ambient occlusion in the corners of the village; contact shadows under feet are soft.
- OTS shots barely show the near shoulder; the camera needs a "shoulder in frame" rule.
- The synthesized music is pleasant but plain; a licensed track of the user's own lifts it a lot.
