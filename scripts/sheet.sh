#!/bin/bash
# sheet.sh [dir]: contact sheets (4 x 2) of the stills in dir, in time order -> dir/sheet-NN.jpg
d=${1:-out/stills}; cd "$d" || exit 1
rm -f sheet-*.jpg; ls t*.jpg > /dev/null 2>&1 || exit 1
ffmpeg -v error -y -pattern_type glob -i 't*.jpg' -vf "scale=360:-1,drawtext=text='%{metadata\:lavf.image2dec.source_basename}':x=6:y=6:fontsize=18:fontcolor=white:box=1:boxcolor=black@0.5,tile=6x2" sheet-%02d.jpg 2>/dev/null || ffmpeg -v error -y -pattern_type glob -i 't*.jpg' -vf "scale=360:-1,tile=6x2" sheet-%02d.jpg
ls "$PWD"/sheet-*.jpg
