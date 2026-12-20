# The look

Measured from a 28 s villager comedy Short with 16 million views (1080x1920, 24 fps), frame by frame, and how
craftcast gets each part. We take the genre's grammar (blocky villagers, a sunny village, fast close-ups), never its
assets: every texture and model here is drawn by our own code with our own palette.

## Picture

| What the reference does | How craftcast does it |
|---|---|
| Cuboid head, long cuboid nose from the eye line down, one thick dark brow, white eyes with a green iris on the inner side, a darker band of skin under the eyes | `Char` in `cc.py`: skull 8x10x8 px, nose 2x4x2 px (`nose_len`), brow halves that tilt and lift, eye whites, iris, glint and lids as thin layers that move |
| The mouth shows dark red inside with teeth either side of the nose when they talk | mouth interior, teeth and tongue under the nose, opened by the voice loudness |
| Robe with folded arms, short legs; a kid is mostly head | `robe` 8x6x16 px, folded sleeves + bar, free arms for gestures, `kid: true` = 0.56 body, 0.8 head |
| Pixel textures, 16 px a block, sharp | numpy-painted tiles, Closest interpolation, never smoothed |
| Bright, warm, saturated daylight, soft shadows, blue sky with blocky clouds | AgX Punchy, exposure 0.2, a warm sun (angle 3 degrees for soft edges) plus a shadowless fill from the other side, a warm ambient for lighting while the camera sees a blue gradient sky, saturation 1.22, a little bloom |
| Shallow depth of field on every close-up | f/1.4 to f/2.8 on ecu/cu/mcu, focus on the front of the face (`world_face`), not the middle of the head |
| Village: grass, paths, plank houses, cobble, logs, lanterns, trees, hay | `World`: voxel mesh with hidden faces removed, houses, stalls with awnings, trees, lanterns with real light, cross-quad grass and flowers |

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
