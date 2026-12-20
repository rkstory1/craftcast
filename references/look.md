# The look

Measured from a 28 s villager comedy Short with 16 million views (1080x1920, 24 fps), frame by frame, and how
craftcast gets each part. We take the genre's grammar (blocky villagers, a sunny village, fast close-ups), never its
assets: every texture and model here is drawn by our own code with our own palette.

## Picture

| What the reference does | How craftcast does it |
|---|---|
| Cuboid head, long cuboid nose from the eye line down, one dark brown brow, cream eye whites (brighter than the skin) with a big saturated green pupil on the inner side, a slightly darker band of skin under the eyes | `Char` in `cc.py`: skull 8x10x8 px, nose 2x4x2 px (`nose_len`), brow halves (#4a2a14) that tilt and lift, eye whites (#f4ead6, a little emissive), a green pupil (#0c9a1a), lids a shade darker than the skin, as thin layers that move |
| Warm peach skin: about #e9a26f lit, #b86a3c in shade, a darker orange nose (#c9733a) | default skin #e8955c, under the mouth #d9864e, nose #c96f34; almost no noise on skin |
| Every cube has small rounded edges that catch a highlight line (head, nose, arms, robe). The strongest "premium 3D" cue | `bevel()` on every character part: 0.3 texture px wide, 3 segments, hardened normals so the faces stay flat (`cc.BEVEL`, 0 = sharp) |
| The mouth shows dark red inside with teeth either side of the nose when they talk | mouth interior, teeth and tongue under the nose, opened by the voice loudness |
| Robe with folded arms, short legs; a kid is mostly head | `robe` 8x6x16 px, folded sleeves + bar, free arms for gestures, `kid: true` = 0.56 body, 0.8 head |
| Pixel textures, 16 px a block, sharp | numpy-painted tiles, Closest interpolation, never smoothed |
| Contrasty warm daylight: real shadow sides, highlights near white, not oversaturated (measured luma std 0.188, saturation 0.55, 98th percentile 0.76) | AgX with the Medium High Contrast look, exposure 0, a strong warm key sun (energy 7, angle 2 degrees) over a weak world light (0.55) and a faint fill (0.45), saturation 0.98, a little bloom. Then finish.py grades every frame: a curve that moves the 2nd percentile from 0.12 to 0.07 and the 98th from 0.70 to 0.75, skin (hue 16 to 32 degrees) pulled to peach, everything else 16% less saturated. The finished demo measures luma std 0.19, saturation 0.58, 2nd percentile 0.07, 98th 0.77 (before: 0.12, 0.73, 0.12, 0.62) |
| Dark creases under the nose and brow, between head and body, contact shadows at the feet | Eevee raytracing on (screen tracing, denoised) with horizon-scan GI for ambient occlusion, 32 samples |
| Strong blue sky with flat blocky clouds, shaded a little underneath | a layer of 4 m cloud slabs from blocky noise at 42 m (`clouds` in world.json = how cloudy), white tops, blue-grey bottoms |
| Motion blur on anything that moves fast | Eevee motion blur, shutter 0.25, opening on the frame; the camera is baked in steps so a cut never smears |
| Foreground over the shoulder stays small (under about 15% of the frame) | `ots` sits 0.9 m behind and 0.6 head widths to the side of the near person, at least 0.8 of an adult's size even over a kid |
| The face is never hidden behind someone | the camera bake ray casts from the lens to the face on every frame and steps in until it is clear; a shot that is blocked a quarter of the time gets a wider lens in the same ratio, so the framing stays the same |
| Shallow depth of field on every close-up, long lenses, the whole head in frame (never half a face) | `ecu` is a whole face, `cu` head and collar, `mcu` head and chest, on 55 to 60 mm lenses at f/2 to f/2.4, focus on the front of the face (`world_face`) |
| Village: grass, paths, plank houses, cobble, logs, lanterns and wall torches glowing warm, flowers and tall grass near the camera, trees, hay | `World`: voxel mesh with hidden faces removed, houses, stalls with awnings, trees, lanterns and wall `torches` with real light, `plants` placed by hand near the cameras plus scattered grass and flowers |
| Heads move while they talk | a head bob on the syllables, a slow tilt and turn, a body sway, all driven by the voice, on every line |

## Editing

- A cut every 1 to 1.5 s (the demo averages 1.30 s over 26 shots). Close-ups are most of the shots.
- First shot a wide that shows the place and who is in it. The punch line gets a wider shot so the room can see it.
- Low angles for a kid's big moment, a high angle to look down on someone small or stuck, over-the-shoulder for
  arguments, ECU for the face that sells the joke.
- Handheld drift on everything (a few mm), a hit shake on impacts.

## Captions

2 to 4 words at a time, big pixel font (108 px at 1080 wide), a colour per speaker (yellow, blue, green), a dark
outline and drop shadow, centred a little below the middle, a small pop as each group appears.

## Sound

Birds and a soft breeze under everything, footsteps on walks, a bonk and a crunch on hits, a boing on jumps, a bling
when an item appears, a light plucked-string loop that ducks under the voices, a chime on the logo.
