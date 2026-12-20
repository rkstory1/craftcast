# Lessons from the demo (First Trade, 20 Dec 2026)

## Real numbers (M2 Pro Mac mini, Blender 5.3, Eevee)

| Step | Time |
|---|---|
| build.py (whole scene, 3 characters, village, 26 shots, all baked) | about 2 s |
| a half-size still | about 0.5 s (the first one 7 s while shaders compile) |
| a full-size still, 16 samples | 1.1 to 1.5 s |
| full render, 814 frames, 1080x1920, 16 samples | 704 s (11.7 min), 0.86 s a frame (demo, 3 characters) |
| full render, 868 frames, second short (3 characters, glass bits, more two-shots) | 954 s (15.9 min), 1.1 s a frame |
| full render with the new look (bevels, ray tracing, motion blur, torches), 814 frames, 32 samples | 1706 s (28.4 min), 2.1 s a frame |
| second short with the new look, 868 frames, 32 samples | 1344 s (22.4 min), 1.55 s a frame |
| 4K (2160x3840, 32 samples), measured on 6 demo frames | about 7.3 s a frame, 3.6x the 1080p time: about 100 min for 35 s |
| finish.py with the grade | about 70 s |
| finish.py (captions, sting, mix, encode) | about 35 s |
| sound.py | about 4 s on its own, 45 s while a render runs |

So a 30 s short renders in about 25 to 30 minutes with the new look (it was 10 to 16 before it). 4K (`render.sh 200 32`) is about 3.6x the time, so start it at night.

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

## The look upgrade (20 Dec 2026, side by side with the reference)

- Measured, not guessed: luma std, mean saturation and the 2nd/98th luma percentiles on 1 fps frames. Reference:
  0.188, 0.55, 0.07, 0.76. First render: 0.127, 0.73, 0.12, 0.62 (flat, too colourful, grey blacks).
- AgX + Medium High Contrast, a stronger sun over a weaker sky, bevels on every cube, ray traced shadows and GI,
  emissive eye whites, warm peach skin, torches, plants and a cloud layer took it to 0.168, 0.58, 0.095, 0.73.
- The last step is cheapest in post: finish.py grades every frame (curve + skin + saturation): 0.191, 0.58, 0.072,
  0.766. No re-render needed to tune it.
- Longer lenses push the camera back, and then it lands behind walls and other people. Fixed in the engine: the
  camera bake ray casts to the face every frame and steps in until it is clear; a shot blocked a quarter of the time
  also gets a wider lens so the framing stays. This found a one-frame flash in the demo (the camera inside the counter
  on the first frame of a shot) that flicker.py had missed.
- OTS over a kid put the kid's head over a third of the frame. The side offset now never shrinks below 0.8 of an
  adult's, and the camera sits a little further back.
- Explicit shot overrides (`back`, `side`, `dist`, `lens`) keep their meaning; if the engine default changes,
  check the shots that set them (First Trade shot 8 needed `back` -0.5 and `side` -0.98 to keep its framing).

## Still weak (next steps)

- Mouths only open and close (no shapes); the reference also squashes the whole head on big reactions.
- No ambient occlusion in the corners of the village; contact shadows under feet are soft.
- OTS over a much taller character onto a kid still fails (build.py warns). A plain cu or mcu with another person
  right next to the camera can still put a big blurred head in the foreground (002 shot 22); move it in shots.json.
- The synthesized music is pleasant but plain; a licensed track of the user's own lifts it a lot.
