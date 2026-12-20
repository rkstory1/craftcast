#!/bin/bash
# craftcast setup.
#   setup.sh check             what is installed and what is missing (changes nothing)
#   setup.sh install           installs what is missing: Blender, ffmpeg, Python packages (numpy, pillow,
#                              faster-whisper), and the free pixel font Pixelify Sans (SIL Open Font License)
#   setup.sh new 002-my-short  a new, empty short in the workspace (script template, empty cast, world and shots)
#   setup.sh demo              copies the demo (First Trade, with its voices) to 000-demo, builds it and renders a
#                              contact sheet of one still per shot (proves it works)
#   setup.sh doctor            check, then a one-frame test render of a blocky villager
# Shared installs live in ~/.craftcast (Python venv, the font, the path to Blender).
# Shorts live in $CRAFTCAST_HOME (default ~/craftcast-videos), one folder each.
set -e
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
HOME_DIR="${CRAFTCAST_HOME:-$HOME/craftcast-videos}"
SHARED="$HOME/.craftcast"; VENV="$SHARED/venv"; FONT="$SHARED/kit/fonts/PixelifySans.ttf"
FONT_URL="https://github.com/google/fonts/raw/main/ofl/pixelifysans/PixelifySans%5Bwght%5D.ttf"
ok() { printf "  \033[32mOK\033[0m       %s\n" "$1"; }
no() { printf "  \033[31mMISSING\033[0m  %s\n" "$1"; MISSING=1; }
have() { command -v "$1" >/dev/null 2>&1; }
OS="$(uname -s)"; mkdir -p "$SHARED/kit/fonts"

blender_bin() {
  for b in "${BLENDER:-}" "$(cat "$SHARED/blender" 2>/dev/null)" /Applications/Blender.app/Contents/MacOS/Blender \
           "$HOME/Applications/Blender.app/Contents/MacOS/Blender" "$(command -v blender 2>/dev/null)" "$SHARED"/blender-*/blender; do
    [ -n "$b" ] && [ -x "$b" ] && { echo "$b"; return; }
  done
}
bver() { "$1" -b --version 2>/dev/null | awk '/^Blender/{print $2; exit}'; }
pybin() {
  for p in python3.12 python3.11 python3.10 python3.13 python3; do
    if have $p && $p -c 'import sys; exit(0 if (3,9) <= sys.version_info[:2] <= (3,13) else 1)' 2>/dev/null; then echo $p; return; fi
  done
}

check() {
  MISSING=0; echo "craftcast check ($OS)"
  B=$(blender_bin)
  if [ -n "$B" ]; then
    V=$(bver "$B"); M=${V%%.*}; m=$(echo "$V" | cut -d. -f2)
    if [ "$M" -gt 4 ] || { [ "$M" -eq 4 ] && [ "$m" -ge 2 ]; }; then ok "Blender $V ($B)"; echo "$B" > "$SHARED/blender"; else no "Blender 4.2 or newer (found $V)"; fi
  else no "Blender 4.2 or newer"; fi
  have ffmpeg && ok "ffmpeg" || no "ffmpeg"
  PY=$(pybin); [ -n "$PY" ] && ok "python $($PY -V 2>&1 | cut -d' ' -f2)" || no "python 3.9 to 3.13"
  if [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -c "import numpy, PIL, faster_whisper" 2>/dev/null; then ok "python packages (numpy, pillow, faster-whisper)"; else no "python packages in $VENV"; fi
  [ -s "$FONT" ] && ok "pixel font (Pixelify Sans, OFL)" || no "pixel font $FONT"
  echo "  workspace: $HOME_DIR"
  [ "$MISSING" = 0 ] && echo "Everything is ready." || echo "Run: setup.sh install"
}

install_blender() {
  [ -n "$(blender_bin)" ] && return
  REL=$(curl -sL https://download.blender.org/release/ | grep -oE 'Blender[0-9]+\.[0-9]+/' | sort -uV | tail -1)
  if [ "$OS" = Darwin ]; then
    ARCH=$([ "$(uname -m)" = arm64 ] && echo arm64 || echo x64)
    F=$(curl -sL "https://download.blender.org/release/$REL" | grep -oE "blender-[0-9.]+-macos-$ARCH\.dmg" | sort -uV | tail -1)
  else
    F=$(curl -sL "https://download.blender.org/release/$REL" | grep -oE 'blender-[0-9.]+-linux-x64\.tar\.xz' | sort -uV | tail -1)
  fi
  [ -n "$F" ] || { echo "Could not find a Blender download. Install it from https://www.blender.org/download/ and run this again."; exit 1; }
  echo "downloading $F from download.blender.org (about 350 MB)"
  T=$(mktemp -d); curl -L --progress-bar -o "$T/$F" "https://download.blender.org/release/$REL$F"
  SUM=$(curl -sL "https://download.blender.org/release/$REL$(echo $F | sed -E 's/-(macos|linux).*//').sha256" | grep "$F" | cut -d' ' -f1)
  GOT=$(shasum -a 256 "$T/$F" | cut -d' ' -f1)
  [ -n "$SUM" ] && [ "$SUM" = "$GOT" ] && echo "checksum OK" || { echo "checksum does not match: stopping"; exit 1; }
  if [ "$OS" = Darwin ]; then
    hdiutil attach -nobrowse -quiet "$T/$F" -mountpoint "$T/mnt"
    DEST=/Applications; [ -w /Applications ] || DEST="$HOME/Applications"; mkdir -p "$DEST"
    cp -R "$T/mnt/Blender.app" "$DEST/"; hdiutil detach -quiet "$T/mnt"
    echo "$DEST/Blender.app/Contents/MacOS/Blender" > "$SHARED/blender"
  else
    tar -xf "$T/$F" -C "$SHARED"; D=$(ls -d "$SHARED"/blender-*-linux-x64 | tail -1); ln -sfn "$D" "$SHARED/blender-app"
    echo "$D/blender" > "$SHARED/blender"
  fi
  rm -rf "$T"
}

install() {
  if [ "$OS" = Darwin ]; then
    if ! have ffmpeg || [ -z "$(pybin)" ]; then
      if ! have brew; then
        echo "Homebrew is needed to install ffmpeg and Python on a Mac. It asks for your Mac password, so run it yourself:"
        echo '  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
        echo "then run setup.sh install again."; exit 1
      fi
      have ffmpeg || brew install ffmpeg
      [ -n "$(pybin)" ] || brew install python@3.12
    fi
  else
    NEED=""; have ffmpeg || NEED="$NEED ffmpeg"; [ -n "$(pybin)" ] || NEED="$NEED python3 python3-venv"
    [ -z "$NEED" ] || { echo "Install these first (needs your password): sudo apt-get install -y$NEED"; exit 1; }
  fi
  install_blender
  PY=$(pybin)
  [ -x "$VENV/bin/python" ] || { echo "creating the Python environment in $VENV"; $PY -m venv "$VENV"; }
  "$VENV/bin/python" -m pip install -q --upgrade pip
  "$VENV/bin/python" -m pip install -q numpy pillow faster-whisper
  [ -s "$FONT" ] || { echo "downloading Pixelify Sans (SIL Open Font License) from the Google Fonts repository"; curl -sL -o "$FONT" "$FONT_URL"; }
  check
}

new() {
  NAME="$1"; FROM="${2:-$SKILL/templates/project}"; [ -n "$NAME" ] || { echo "usage: setup.sh new 002-short-name"; exit 1; }
  D="$HOME_DIR/$NAME"; [ -e "$D" ] && { echo "$D already exists"; exit 1; }
  mkdir -p "$D"/{voice/raw,voice/orig,out}
  cp -R "$FROM/." "$D/"
  sed -i '' "s/\"SLUG\"/\"$NAME\"/" "$D/project.json" 2>/dev/null || sed -i "s/\"SLUG\"/\"$NAME\"/" "$D/project.json"
  for f in "$SKILL"/scripts/*.py; do ln -sf "$f" "$D/$(basename $f)"; done
  for f in render.sh sheet.sh; do ln -sf "$SKILL/scripts/$f" "$D/$f"; done
  printf '#!/bin/bash\nexec "%s/bin/python" "$@"\n' "$VENV" > "$D/py"; chmod +x "$D/py"
  cat > "$D/bl" <<EOF
#!/bin/bash
# blender for this short: ./bl build.py | ./bl stills 0.5 2.5 ... | ./bl shots (one still per shot) | ./bl open
B=\$(cat ~/.craftcast/blender)
export CRAFTCAST_ENGINE="$SKILL/blender"
case "\$1" in
  stills) shift   # each round goes to its own folder (out/stills/01, 02 ...); out/stills/latest points at the newest
    i=1; while [ -e "out/stills/\$(printf %02d \$i)" ]; do i=\$((i+1)); done; R="out/stills/\$(printf %02d \$i)"; mkdir -p "\$R"
    ln -sfn "\$(printf %02d \$i)" out/stills/latest
    "\$B" -b scene.blend -P "\$CRAFTCAST_ENGINE/stills.py" -- "\$R" "\$@" 2>&1 | grep -E "^still|Error|Trace"; bash sheet.sh "\$R";;
  tut) shift; "\$B" -b -P "\$CRAFTCAST_ENGINE/tut.py" -- "\$@" 2>&1 | grep -E "^wrote|Error|Trace"; bash sheet.sh "\$2" >/dev/null 2>&1; ls "\$PWD/\$2"/sheet-*.jpg 2>/dev/null;;
  shots) T=\$(python3 -c "import json;d=json.load(open('out/cuts.json'));c=d['cuts']+[d['frames']/d['fps']];print(' '.join(f'{(a+b)/2:.2f}' for a,b in zip(c,c[1:])))"); "\$0" stills \$T;;
  open) open -a "\$(dirname "\$(dirname "\$B")")" scene.blend 2>/dev/null || "\$B" scene.blend;;
  build.py) "\$B" -b -P "\$CRAFTCAST_ENGINE/build.py" 2>&1 | grep -vE "^Fra:|INFO|DEBUG|^\\\$";;
  *) F="\$1"; shift; [ -e "\$F" ] || F="\$CRAFTCAST_ENGINE/\$F"; "\$B" -b -P "\$F" "\$@" 2>&1 | grep -vE "^Fra:|INFO|DEBUG|^\\\$";;
esac
EOF
  chmod +x "$D/bl"
  echo "$D"
}

demo() {
  D="$HOME_DIR/000-demo"; [ -e "$D" ] || new 000-demo "$SKILL/examples/first-trade" >/dev/null
  cd "$D"; ./bl build.py | tail -2
  ./bl shots
  echo "open $D/out/stills/latest/sheet-01.jpg (one still per shot)"
}

doctor() {
  check || true
  B=$(blender_bin); [ -n "$B" ] || exit 1
  T=$(mktemp -d); cd "$T"
  cat > t.py <<EOF
import sys, json; sys.path.insert(0, "$SKILL/blender"); import cc, bpy
json.dump({'fps':24,'end':1,'parts':[]}, open('tl.json','w'))
S = cc.Story('tl.json'); cc.scene(S, w=540, h=960, samples=8)
W = cc.World(1); W.ground(8, False); W.build(); cc.sun()
c = cc.Char(S, 'test', {'at': [0, 0], 'face_dir': 0}); c.act(0, face='grin')
cam = cc.Camera(S, [{'at': 0, 'kind': 'mcu', 'who': 'test'}]); cc.bake_all(S, cam)
bpy.context.scene.render.filepath = '$T/doctor.png'; bpy.ops.render.render(write_still=True); print('RENDER OK')
EOF
  "$B" -b -P t.py 2>&1 | grep -E "RENDER OK|Error|Traceback" && echo "test frame: $T/doctor.png"
}

case "$1" in check) check;; install) install;; new) new "$2";; demo) demo;; doctor) doctor;; *) sed -n '2,9p' "$0";; esac
