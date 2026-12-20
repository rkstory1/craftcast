#!/bin/bash
# sheet.sh [dir]: contact sheets of the stills in dir (t*.jpg, or *.png when there are none), in name order -> dir/sheet-NN.jpg
# The tile fits the count: up to 6 stills in one row, up to 12 in two rows, more than 12 make several 6 x 2 sheets.
d=${1:-out/stills}; cd "$d" || exit 1
rm -f sheet-*.jpg
pat='t*.jpg'; ls $pat > /dev/null 2>&1 || pat='*.png'; ls $pat > /dev/null 2>&1 || exit 1
n=$(ls $pat | wc -l | tr -d ' ')
if [ "$n" -le 6 ]; then tile="${n}x1"; elif [ "$n" -le 12 ]; then tile="$(( (n + 1) / 2 ))x2"; else tile="6x2"; fi
ffmpeg -v error -y -pattern_type glob -i "$pat" -vf "scale=360:-1,drawtext=text='%{metadata\:lavf.image2dec.source_basename}':x=6:y=6:fontsize=18:fontcolor=white:box=1:boxcolor=black@0.5,tile=$tile" sheet-%02d.jpg 2>/dev/null \
  || ffmpeg -v error -y -pattern_type glob -i "$pat" -vf "scale=360:-1,tile=$tile" sheet-%02d.jpg
ls "$PWD"/sheet-*.jpg
