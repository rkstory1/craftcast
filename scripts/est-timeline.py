"""est-timeline.py -> an ESTIMATED timeline.json from the script (150 words a minute plus the project.json gaps), so
the cast, world and shots can be built and checked as stills before any voice exists. timeline.py replaces it."""
import json, re
cfg = json.load(open('project.json')); fps = cfg.get('fps', 24)
INTRO, GAP, TAIL, STING = cfg.get('intro', .4), cfg.get('gap', .25), cfg.get('tail', .7), cfg.get('sting', 1.0)
G = {int(k): v for k, v in cfg.get('gaps', {}).items()}
tts = json.load(open('voice/voice-tts.json')); who = json.load(open('voice/speakers.json'))
parts, t = [], INTRO
for i, k in enumerate(sorted(tts, key=int)):
    if i: t += G.get(int(k), GAP)
    ws = re.sub(r'\[[a-z ,]+\]\s*', '', tts[k]).split(); s = 0; words = []
    for w in ws:
        d = max(.2, len(re.sub(r'\W', '', w)) * .075) + (.2 if w[-1] in '.!?' else 0)
        words.append({'w': w.strip(' ,.!:;"?').lower(), 't': w, 's': round(t + s, 3), 'e': round(t + s + d * .85, 3)}); s += d
    parts.append({'n': int(k), 'who': who[k], 'start': round(t, 3), 'dur': round(s, 3), 'words': words}); t += s
json.dump({'fps': fps, 'end': round(t + TAIL + STING, 3), 'sting': STING, 'estimated': True, 'parts': parts}, open('timeline.json', 'w'))
print(f'ESTIMATED length {t + TAIL + STING:.1f} s')
