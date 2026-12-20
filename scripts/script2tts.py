"""script2tts.py -> voice/voice-tts.json (text per line) and voice/speakers.json (who says it) from script.md.
Each line is "### NN speaker" followed by a fenced block; a [direction] tag first is read by eleven_v4.
Prints lines, words, characters and the credit cost (about 0.5 credit per character of the prompt, tag included,
measured: 222 charged for 444 characters; the demo cost 0.73 a character, so allow up to 0.75) and the talk time. The connector's estimate_only call is the final word."""
import re, json, os
s = open('script.md').read()
blocks = re.findall(r'### (\d+) (\S+).*?\n```\n(.*?)\n```', s, re.S)
if not blocks: raise SystemExit('no lines found: every line needs "### NN speaker" and a fenced block under it')
cast = json.load(open('cast.json')) if os.path.exists('cast.json') else {}
d = {n: b.strip() for n, _, b in blocks}; who = {n: w.lower() for n, w, _ in blocks}
for n, w in who.items():
    if cast and w not in cast: print(f'  line {n}: speaker "{w}" is not in cast.json')
os.makedirs('voice/raw', exist_ok=True)
json.dump(d, open('voice/voice-tts.json', 'w'), indent=1); json.dump(who, open('voice/speakers.json', 'w'), indent=1)
clean = lambda b: re.sub(r'\[[a-z ,]+\]\s*', '', b)
w = sum(len(clean(b).split()) for b in d.values()); c = sum(len(b) for b in d.values())
print(f'{len(d)} lines, {w} words, {c} characters with tags (about {round(c * 0.5)} credits on eleven_v4, allow up to {round(c * 0.75)}; one take each), about {w / 150 * 60:.0f} s of talk')
for n, b in d.items():
    if '—' in b or '–' in b: print(f'  line {n}: long dash, rewrite it')
