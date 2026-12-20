# craftcast

A Claude Code skill that makes blocky village comedy Shorts: cuboid villagers with long noses, one thick brow and
faces that really act, in a sunny pixel-textured village, with shallow depth of field, a cut every second or so,
several voices, captions in a pixel font and a logo sting. Rendered in real Blender (Eevee) from Python on your own
computer. No video model, no image generator, no paid kit, no game assets: every texture, model and sound is made by
the code.

![demo](docs/demo.jpg)

## Install

Ask Claude Code: **install the skill from github.com/rkstory1/craftcast**

(or by hand: `git clone https://github.com/rkstory1/craftcast ~/.claude/skills/craftcast`)

Then say: `Use craftcast to make a Short about <a small situation in a village>`. The first time, it checks your
computer and installs Blender, ffmpeg, a few Python packages and the free Pixelify Sans font (it asks first).

macOS (Apple Silicon or Intel) and Linux. Windows: use WSL.

## What you get

- A pitch, a 25 to 45 s script in short lines, a cast of villagers (colours, hats, aprons, kids)
- Voices with ElevenLabs (the connector or your own API key, estimate first) or your own recordings, timed to the word
  offline with faster-whisper
- The village and every shot built in Blender from three small JSON files, one still per shot before any render
- A synthesized soundtrack (music, birds, steps, bonks), captions coloured per speaker, a logo sting
- 1080x1920 MP4 (4K if you want) and a phone copy. The 34.9 s demo renders in about 28 minutes on an M2 Pro (2.1 s a frame with ray traced shadows and motion blur).

## Licences

The skill: MIT. Blender: GPL (free for any video). Pixelify Sans: SIL Open Font License. Everything else is made by
the code. Use only music you have the rights to. Do not add Mojang textures, skins, sounds or the Minecraft font.
