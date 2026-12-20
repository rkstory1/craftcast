"""finish.py: burns the captions into the rendered frames, adds the logo sting, lays the mix under it and writes
out/final.mp4 (plus out/phone.mp4, a small copy to check on a phone).
  captions: 2 to 5 words at a time, pixel font, coloured per speaker (project.json "captions"), dark outline and drop
            shadow, centred a little below the middle, a small pop when each group appears
  sting:    our own blocky "craftcast" logo (project.json "logo") over a blurred last frame
  grade:    deeper blacks, a touch more white, skin pushed toward peach #e9a26f (project.json "grade", false = off)
usage (in the video folder, after render.sh and sound.py): ~/.craftcast/venv/bin/python finish.py [out/final.mp4]
a clip from other frames (e.g. a test camera): CC_FRAMES=out/clip CC_T0=14.1 finish.py out/clip.mp4"""
import json, os, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

tl = json.load(open('timeline.json')); pj = json.load(open('project.json'))
FPS = tl.get('fps', 24); STING = tl.get('sting', 0); END = tl['end']
FONT = os.path.expanduser(pj.get('font', '~/.craftcast/kit/fonts/PixelifySans.ttf'))
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out/final.mp4'
FD = os.environ.get('CC_FRAMES', 'out/frames')          # another frame folder (a clip): its first frame is at CC_T0 s
T0 = float(os.environ.get('CC_T0', 0)); CLIP = 'CC_T0' in os.environ
if CLIP: STING = 0
frames = sorted(f for f in os.listdir(FD) if f.endswith('.png'))
W, H = Image.open(os.path.join(FD, frames[0])).size
k = W / 1080
COL = pj.get('captions', {})


# ---------------------------------------------------------------- grade (measured against the reference look)
# Eevee + AgX leaves blacks at about 0.12 and whites at 0.70 (2nd and 98th percentile luma); the reference sits at
# 0.07 and 0.75. A three-segment curve moves those two points and leaves the ends at 0 and 1. Skin (hue 15 to 32
# degrees, the sand and planks sit at 34 to 36) gets its hue pulled to 25 and its saturation lifted toward 0.56, so a
# pale or pink face reads peach like #e9a26f. Everything else loses 16% saturation, which the curve adds back.
# Measured on First Trade: luma std 0.168 -> 0.191, saturation 0.58, 2nd pct 0.095 -> 0.072, 98th 0.727 -> 0.766.
GR = pj.get('grade', {})
if GR is not False:
    (b0, b1), (w0, w1) = GR.get('black', [.12, .07]), GR.get('white', [.70, .75])
    x = np.arange(256) / 255
    LUT = (np.interp(x, [0, b0, w0, 1], [0, b1, w1, 1]) * 255 + .5).clip(0, 255).astype(np.uint8).tolist()
    SKIN = GR.get('skin', 1.0); SAT = GR.get('sat', .84)   # the curve adds saturation; take it back outside skin


def grade(im):
    if GR is False: return im
    if SKIN or SAT != 1:
        hsv = np.asarray(im.convert('HSV')).astype(np.float32)
        h, s, v = hsv[..., 0] * (360 / 255), hsv[..., 1] / 255, hsv[..., 2] / 255
        w = np.clip(1 - np.abs(h - 24) / 8, 0, 1) * np.clip((s - .18) / .1, 0, 1) * np.clip((v - .2) / .15, 0, 1) * SKIN
        h = h + w * (25 - h) * .7
        s = s * (SAT + (1 - SAT) * w) + w * np.clip(.56 - s, 0, None) * .6
        hsv[..., 0] = h * (255 / 360); hsv[..., 1] = s * 255
        im = Image.fromarray(hsv.round().clip(0, 255).astype(np.uint8), 'HSV').convert('RGB')
    return im.point(LUT * 3)


# ---------------------------------------------------------------- caption groups
def groups(words, maxw=4):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        end_punct = re.search(r'[.!?]$', w['t']) or (w['t'].endswith(',') and len(cur) >= 3)
        gap = i + 1 < len(words) and words[i + 1]['s'] - w['e'] > .35
        tail1 = i + 1 < len(words) and re.search(r'[.!?]$', words[i + 1]['t']) and not end_punct and len(cur) < maxw + 1
        if (len(cur) >= maxw and not tail1) or end_punct or gap:
            if len(cur) == 1 and out and not end_punct and len(out[-1]) < 5 and not gap: out[-1].append(w); cur = []; continue
            out.append(cur); cur = []
    if cur: out.append(cur)
    return out


caps = []
for p in tl['parts']:
    g = groups(p['words'])
    for j, grp in enumerate(g):
        t0 = grp[0]['s'] - .04
        t1 = g[j + 1][0]['s'] - .04 if j + 1 < len(g) else grp[-1]['e'] + .3
        caps.append((t0, t1, ' '.join(w['t'] for w in grp), COL.get(p.get('who'), '#ffffff')))
for i in range(len(caps) - 1):                      # never two at once
    if caps[i][1] > caps[i + 1][0]: caps[i] = (caps[i][0], caps[i + 1][0], caps[i][2], caps[i][3])

if os.environ.get('CC_LIST'):                       # just print the caption groups
    for c in caps: print(f'{c[0]:6.2f} {c[1]:6.2f} {c[3]} {c[2]}')
    raise SystemExit
font = ImageFont.truetype(FONT, int(pj.get('caption_size', 108) * k))
cache = {}


def cap_img(text, col):
    if (text, col) in cache: return cache[(text, col)]
    words = text.split(); lines, cur = [], ''
    for w in words:                                  # wrap to 80% width
        t = (cur + ' ' + w).strip()
        if font.getlength(t) > W * .86 and cur: lines.append(cur); cur = w
        else: cur = t
    lines.append(cur)
    lh = int(font.size * 1.12); pad = int(24 * k)
    im = Image.new('RGBA', (W, lh * len(lines) + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    so = int(9 * k); sw = int(10 * k)
    for li, ln in enumerate(lines):
        x = (W - font.getlength(ln)) / 2; y = pad + li * lh
        d.text((x + so, y + so), ln, font=font, fill=(20, 14, 10, 200), stroke_width=sw, stroke_fill=(20, 14, 10, 200))
        d.text((x, y), ln, font=font, fill=col, stroke_width=sw, stroke_fill=(28, 20, 14, 255))
    cache[(text, col)] = im
    return im


def caption_at(t):
    for t0, t1, text, col in caps:
        if t0 <= t < t1: return cap_img(text, col), t - t0
    return None, 0


# ---------------------------------------------------------------- the sting (own logo, drawn here)
def logo_img(word, size):
    f = ImageFont.truetype(FONT, size)
    tw = int(f.getlength(word)); bs = int(size * .9)
    im = Image.new('RGBA', (bs + int(size * .3) + tw + 40, int(size * 1.6)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    # a pixel clapperboard with a play button (our own icon; deliberately not a grass block or anything from the game)
    px = bs // 8; ox, oy = 10, int((im.height - bs) / 2)
    ICON = ['KKWWKKWW', 'KWWKKWWK', 'DDDDDDDD', 'OOWWOOOO', 'OOWWWWOO', 'OOWWWWOO', 'OOWWOOOO', 'OOOOOOOO']
    PAL = {'K': (34, 30, 38), 'W': (250, 246, 236), 'O': (242, 140, 40), 'D': (206, 108, 26)}
    for yy, row in enumerate(ICON):
        for xx, ch in enumerate(row):
            d.rectangle([ox + xx * px, oy + yy * px, ox + (xx + 1) * px - 1, oy + (yy + 1) * px - 1], fill=PAL[ch] + (255,))
    x = ox + bs + int(size * .3); y = int((im.height - size * 1.15) / 2)
    d.text((x + 6, y + 6), word, font=f, fill=(20, 14, 10, 200), stroke_width=8, stroke_fill=(20, 14, 10, 200))
    d.text((x, y), word, font=f, fill=(255, 255, 255), stroke_width=8, stroke_fill=(28, 20, 14))
    return im


# ---------------------------------------------------------------- write
os.makedirs(os.path.dirname(OUT) or '.', exist_ok=True)
enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                        '-ss', str(T0), '-i', 'out/mix.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-crf', '15', '-preset', 'slow',
                        '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
last = None
for i, f in enumerate(frames):
    t = T0 + i / FPS
    im = grade(Image.open(os.path.join(FD, f)).convert('RGB'))
    c, age = caption_at(t)
    if c is not None:
        s = 1.0 if age > .12 else .72 + .36 * (age / .12) - .08 * (age / .12) ** 2   # pop in with a small overshoot
        cw, ch = int(c.width * s), int(c.height * s)
        cc = c.resize((cw, ch), Image.LANCZOS) if s != 1 else c
        im.paste(cc, ((W - cw) // 2, int(H * .64 - ch / 2)), cc)
    enc.stdin.write(im.tobytes()); last = im
nst = int(round(STING * FPS))
if nst:
    bg = last.filter(ImageFilter.GaussianBlur(28 * k)); bg = Image.blend(bg, Image.new('RGB', bg.size, (30, 90, 170)), .35)
    logo = logo_img(pj.get('logo', 'craftcast'), int(150 * k))
    for j in range(nst):
        u = j / max(nst - 1, 1); s = min(1, .5 + 1.4 * u) if u < .3 else 1 + .06 * max(0, .45 - u)
        lg = logo.resize((int(logo.width * s), int(logo.height * s)), Image.LANCZOS)
        im = bg.copy(); im.paste(lg, ((W - lg.width) // 2, (H - lg.height) // 2), lg)
        enc.stdin.write(im.tobytes())
enc.stdin.close(); enc.wait()
if not CLIP: subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', OUT, '-vf', 'scale=720:-2', '-c:v', 'libx264', '-crf', '24', '-c:a', 'aac', '-b:a', '128k',
                os.path.join(os.path.dirname(OUT) or '.', 'phone.mp4')], check=True)
print(OUT, f'{(len(frames) + nst) / FPS:.2f} s', f'{len(caps)} captions')
