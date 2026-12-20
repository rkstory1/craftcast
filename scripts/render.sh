#!/bin/bash
# render.sh: render every frame of scene.blend to out/frames (PNG), then write out/raw.mp4 (picture only).
# usage (in the video folder): bash render.sh [scale%] [samples]   e.g. bash render.sh 100 16   or 200 16 for 4K
set -e
SCALE=${1:-100}; SAMPLES=${2:-16}
B=$(cat ~/.craftcast/blender 2>/dev/null || echo /Applications/Blender.app/Contents/MacOS/Blender)
mkdir -p out/frames; rm -f out/frames/f*.png
T0=$(date +%s)
"$B" -b scene.blend --python-expr "import bpy;s=bpy.context.scene;s.render.resolution_percentage=$SCALE;s.eevee.taa_render_samples=$SAMPLES;s.render.image_settings.file_format='PNG';s.render.image_settings.color_depth='8'" \
  -o "$PWD/out/frames/f####" -a 2>&1 | grep -E "^Fra:[0-9]+ .*Rendering|Error|Saved" | awk 'NR%48==0' || true
T1=$(date +%s)
N=$(ls out/frames/f*.png | wc -l | tr -d ' ')
FPS=$(python3 -c "import json;print(json.load(open('timeline.json')).get('fps',24))")
ffmpeg -y -loglevel error -framerate $FPS -start_number 1 -i out/frames/f%04d.png -c:v libx264 -crf 14 -preset slow -pix_fmt yuv420p out/raw.mp4
echo "$(date '+%F %T') render scale=$SCALE samples=$SAMPLES frames=$N seconds=$((T1-T0)) per_frame=$(python3 -c "print(round(($T1-$T0)/max($N,1),2))")" | tee -a out/render-times.txt
