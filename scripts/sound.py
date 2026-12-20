"""sound.py: the whole soundtrack, made from nothing (no libraries, no downloads, nothing to license).
  voice  voice/NN.mp3 placed on timeline.json
  music  a light plucked-string loop (Karplus-Strong), ducked under the voice
  air    village ambience: soft wind and synthesized birds
  sfx    project.json "sfx": [[time or cue, kind, gain], ...]
         kinds: step, steps (a walk: [t, "steps", gain, until]), thud, bonk, crunch, pop, whoosh, boing, chime, bling
  sting  the logo chime at the end
writes out/mix.wav (48 kHz stereo). usage: ~/.craftcast/venv/bin/python sound.py"""
import json, os, subprocess, sys
import numpy as np

SR = 48000
rng = np.random.default_rng(7)
tl = json.load(open('timeline.json')); pj = json.load(open('project.json'))
END = tl['end']; N = int(END * SR) + SR // 2
L = np.zeros(N); R = np.zeros(N)


def cue(c):
    if isinstance(c, (int, float)): return float(c)
    c = str(c); off = 0.0
    for sep in ('+', '-'):
        if sep in c[2:]:
            i = c.rindex(sep); off = float(c[i:]); c = c[:i]; break
    n, w = c.split(':'); p = next(p for p in tl['parts'] if p['n'] == int(n))
    return next(x['s'] for x in p['words'] if x['w'] == w) + off


def add(sig, t, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= N or i + len(sig) <= 0: return
    if i < 0: sig = sig[-i:]; i = 0
    sig = sig[:N - i]
    L[i:i + len(sig)] += sig * gain * np.sqrt(0.5 * (1 - pan)); R[i:i + len(sig)] += sig * gain * np.sqrt(0.5 * (1 + pan))


def env(n, a=0.002, d=0.1):
    t = np.arange(n) / SR
    return np.minimum(t / max(a, 1e-4), 1) * np.exp(-t / d)


def lp(x, k=0.2):
    y = np.empty_like(x); acc = 0.0
    kk = np.broadcast_to(k, x.shape)
    for i in range(len(x)): acc += kk[i] * (x[i] - acc); y[i] = acc
    return y


def lp_fast(x, a):
    """one-pole low pass via cumulative trick (fast for long signals)"""
    from scipy.signal import lfilter  # noqa
    return lfilter([a], [1, a - 1], x)


try:
    import scipy  # noqa
    LP = lambda x, a: lp_fast(x, a) if np.ndim(a) == 0 else lp(x, a)
except Exception:
    LP = lambda x, a: lp(x, a)


def tone(f, dur, wave='sin'):
    t = np.arange(int(dur * SR)) / SR
    ph = 2 * np.pi * np.cumsum(np.broadcast_to(f, t.shape) if np.ndim(f) else np.full(t.shape, f)) / SR
    return np.sin(ph) if wave == 'sin' else np.sign(np.sin(ph)) * .5


def noise(dur): return rng.standard_normal(int(dur * SR))


# ---------------------------------------------------------------- sfx bank
def sfx(kind):
    if kind == 'step':
        n = noise(.07); return LP(n, .25) * env(len(n), .001, .02) * .9
    if kind == 'thud':
        d = .35; t = np.arange(int(d * SR)) / SR
        return (np.sin(2 * np.pi * (55 + 90 * np.exp(-t * 30)) * t) * np.exp(-t * 9) + LP(noise(d), .08) * np.exp(-t * 20) * .6)
    if kind == 'bonk':
        d = .25; t = np.arange(int(d * SR)) / SR
        return np.sin(2 * np.pi * (520 * np.exp(-t * 6)) * t) * np.exp(-t * 18) * .8 + LP(noise(d), .3) * np.exp(-t * 60) * .3
    if kind == 'crunch':
        d = .45; n = noise(d); g = (rng.random(len(n)) < .004).astype(float)
        g = np.convolve(g, np.ones(200) / 20, 'same')
        return LP(n, .35) * g * np.exp(-np.arange(len(n)) / SR * 5) * .9 + np.pad(sfx('thud'), (0, len(n)))[:len(n)] * .5
    if kind == 'pop':
        d = .12; t = np.arange(int(d * SR)) / SR
        return np.sin(2 * np.pi * (300 + 900 * t / d) * t) * np.exp(-t * 35) * .6
    if kind == 'whoosh':
        d = .45; n = noise(d); t = np.arange(len(n)) / SR
        return LP(n, .05 + .25 * np.sin(np.pi * t / d) ** 2) * np.sin(np.pi * t / d) ** 2 * 1.4
    if kind == 'boing':
        d = .5; t = np.arange(int(d * SR)) / SR
        return np.sin(2 * np.pi * np.cumsum(180 + 120 * np.sin(2 * np.pi * 9 * t) * np.exp(-t * 4)) / SR) * np.exp(-t * 5) * .5
    if kind == 'chime':
        d = 1.4; t = np.arange(int(d * SR)) / SR; s = 0
        for k, f in enumerate((784, 988, 1175, 1568)):
            tt = np.clip(t - k * .07, 0, None); s = s + np.sin(2 * np.pi * f * tt) * np.exp(-tt * 3.5) * (tt > 0) * .25
        return s
    if kind == 'bling':
        d = .6; t = np.arange(int(d * SR)) / SR
        return (np.sin(2 * np.pi * 1760 * t) + .5 * np.sin(2 * np.pi * 2637 * t)) * np.exp(-t * 7) * .35
    raise SystemExit(f'unknown sfx {kind}')


# ---------------------------------------------------------------- voice
def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


VL = np.zeros(N)
for p in tl['parts']:
    v = load(f"voice/{p['n']:02d}.mp3"); i = int(p['start'] * SR); v = v[:N - i]; VL[i:i + len(v)] += v
add(VL, 0, 1.0)

# ---------------------------------------------------------------- music: plucked strings, C G Am F at 104 bpm
def pluck(f, dur=1.2, bright=.5):
    n = int(dur * SR); p = max(int(SR / f), 2); buf = rng.uniform(-1, 1, p) * bright + rng.uniform(-1, 1, p) * (1 - bright) * .3
    out = np.empty(n)
    for i in range(n):
        out[i] = buf[i % p]; buf[i % p] = .996 * .5 * (buf[i % p] + buf[(i + 1) % p])
    return out * env(n, .002, .8)


mus = pj.get('music', {})
if mus.get('on', True):
    bpm = mus.get('bpm', 104); beat = 60 / bpm
    chords = [(261.6, 329.6, 392.0), (196.0, 246.9, 293.7), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6)]
    melody = [659, 0, 784, 659, 587, 0, 523, 587, 659, 0, 523, 440, 392, 0, 440, 523]
    cache = {}
    def P(f, d=1.0, b=.5):
        k = (round(f, 1), d, b)
        if k not in cache: cache[k] = pluck(f, d, b)
        return cache[k]
    M = np.zeros(N); t = 0.0; bar = 0
    stop = END - tl.get('sting', 0)
    while t < stop:
        ch = chords[bar % 4]
        for b in range(4):
            tb = t + b * beat
            if tb >= stop: break
            for k, f in enumerate(ch):                       # strum: down on 1 and 3, up on 2 and 4
                s = P(f if b % 2 == 0 else f * 2, .9, .45); i = int((tb + k * .012) * SR)
                M[i:i + len(s)] += s[:max(0, N - i)] * (.30 if b % 2 == 0 else .18)
            s = P(ch[0] / 2, 1.0, .3); i = int(tb * SR)
            if b in (0, 2): M[i:i + len(s)] += s[:max(0, N - i)] * .35
            for h in (0, 1):                                  # little melody on eighths
                f = melody[(bar * 8 + b * 2 + h) % 16]
                if f:
                    s = P(f, .6, .7); i = int((tb + h * beat / 2) * SR); M[i:i + len(s)] += s[:max(0, N - i)] * .16
        t += 4 * beat; bar += 1
    # duck under the voice (smoothed envelope)
    e = np.abs(VL); w = int(.12 * SR); e = np.convolve(e, np.ones(w) / w, 'same'); e = e / (e.max() + 1e-9)
    duck = 1 - .55 * np.clip(e * 4, 0, 1)
    fade = np.clip((stop - np.arange(N) / SR) / .5, 0, 1)
    add(M * duck * fade, 0, mus.get('gain', .22))

# ---------------------------------------------------------------- air: wind + birds
if pj.get('air', True):
    wind = LP(rng.standard_normal(N), .004); wind = wind / (np.abs(wind).max() + 1e-9)
    add(wind, 0, .05, -.2); add(np.roll(wind, SR // 3), 0, .05, .2)
    t = .3
    while t < END - 1:
        d = rng.uniform(.06, .14); tt = np.arange(int(d * SR)) / SR
        f0 = rng.uniform(2600, 4200); f = f0 + rng.uniform(-900, 900) * np.sin(np.pi * tt / d) + 300 * np.sin(2 * np.pi * 40 * tt)
        chirp = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / d) ** 2
        for k in range(rng.integers(1, 4)): add(chirp, t + k * (d + .04), .045, rng.uniform(-.8, .8))
        t += rng.uniform(.7, 2.2)

# ---------------------------------------------------------------- sfx from the project
for e in pj.get('sfx', []):
    t, kind = cue(e[0]), e[1]; g = e[2] if len(e) > 2 else .6
    if kind == 'steps':
        until = cue(e[3]); k = 0
        while t < until: add(sfx('step'), t, g * rng.uniform(.7, 1), -.3 if k % 2 else .3); t += .27; k += 1
    else: add(sfx(kind), t, g)
if tl.get('sting'): add(sfx('chime'), END - tl['sting'] + .05, .5)

mix = np.stack([L, R], 1)
pk = np.abs(mix).max(); mix = mix / max(pk, 1e-9) * .89
os.makedirs('out', exist_ok=True)
pcm = (mix * 32767).astype('<i2').tobytes()
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 's16le', '-ar', str(SR), '-ac', '2', '-i', '-',
                '-af', 'loudnorm=I=-14:TP=-1.0:LRA=11', '-ar', str(SR), 'out/mix.wav'], input=pcm, check=True)
print('out/mix.wav', round(END, 2), 's')
