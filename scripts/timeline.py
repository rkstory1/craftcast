"""timeline.py -> timeline.json from the paced voice lines: lines back to back with the comic timing in
project.json: "intro" (seconds before the first line), "gap" (default pause), "gaps" {"07": 0.6} (pause BEFORE that
line; negative = overlap, someone cuts in), "tail" (after the last line, before the sting), "sting" (logo card).
Each part keeps its speaker, so the camera, captions and lip sync know who talks."""
import json, subprocess
cfg = json.load(open('project.json')); fps = cfg.get('fps', 24)
INTRO, GAP, TAIL, STING = cfg.get('intro', .4), cfg.get('gap', .25), cfg.get('tail', .7), cfg.get('sting', 1.0)
G = {int(k): v for k, v in cfg.get('gaps', {}).items()}
tts = json.load(open('voice/voice-tts.json')); who = json.load(open('voice/speakers.json')); keys = sorted(tts, key=int)
dur = lambda f: float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout)
parts, t = [], INTRO
for i, k in enumerate(keys):
    n = int(k)
    if i: t += G.get(n, GAP)
    d = dur(f'voice/{k}.mp3'); ws = json.load(open(f'voice/{k}.json'))
    parts.append({'n': n, 'who': who[k], 'start': round(t, 3), 'dur': round(d, 3),
                  'words': [{'w': w['text'].strip(' ,.!:;"?').lower(), 't': w['text'].strip(' "'), 's': round(t + w['start'], 3), 'e': round(t + w['end'], 3)} for w in ws]})
    t += d
end = t + TAIL + STING
json.dump({'fps': fps, 'end': round(end, 3), 'sting': STING, 'estimated': False, 'parts': parts}, open('timeline.json', 'w'), indent=0)
print(f'length {end:.2f} s (sting {STING} s)')
for p in parts: print(f"  {p['n']:02d} {p['who']:8s} {p['start']:6.2f} +{p['dur']:.2f}  {' '.join(w['t'] for w in p['words'])}")
