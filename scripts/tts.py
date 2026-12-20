"""tts.py [--estimate] [--parts 01,02] -> voice/orig/NN.mp3 with ElevenLabs, one file per line, from voice/voice-tts.json.
Each line's speaker comes from voice/speakers.json (script2tts.py writes it) and their voice from project.json
"voices": {"dad": {"voice_id": ...}, ...}. Model from project.json "model" (default eleven_v4, which reads the
[excited] / [whispering] tags). --estimate prints the character count and the credits (about 0.5 a character, tags included) and stops.
Needs ELEVENLABS_API_KEY in the environment (never write the key into a file). Skips lines that already have a file,
so a stopped run can be continued. If your Claude has the ElevenLabs connector, use that instead (see SKILL.md, gate 4):
same text, same voice, one generation per line, no key needed."""
import json, os, re, sys, urllib.request
tts = json.load(open('voice/voice-tts.json')); pj = json.load(open('project.json'))
who = json.load(open('voice/speakers.json'))
only = next((a.split('=', 1)[1] if '=' in a else sys.argv[sys.argv.index(a) + 1] for a in sys.argv if a.startswith('--parts')), None)
keys = [k for k in sorted(tts, key=int) if not only or k in only.split(',')]
model = pj.get('model') or 'eleven_v4'; tags = 'v3' in model or 'v4' in model
text = {k: tts[k] if tags else re.sub(r'\[[a-z ]+\]\s*', '', tts[k]) for k in keys}
os.makedirs('voice/orig', exist_ok=True)
chars = sum(len(text[k]) for k in keys if not os.path.exists(f'voice/orig/{k}.mp3'))
print(f'{len(keys)} lines, {chars} characters still to make (about {round(chars * 0.5)} to {round(chars * 0.75)} credits), model {model}')
if '--estimate' in sys.argv: raise SystemExit
key = os.environ.get('ELEVENLABS_API_KEY') or sys.exit('set ELEVENLABS_API_KEY first (export it in the terminal, do not save it in a file)')
for k in keys:
    out = f'voice/orig/{k}.mp3'
    if os.path.exists(out): continue
    vid = pj['voices'][who[k]]['voice_id']
    body = json.dumps({'text': text[k], 'model_id': model}).encode()
    req = urllib.request.Request(f'https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128', body,
                                 {'xi-api-key': key, 'Content-Type': 'application/json', 'Accept': 'audio/mpeg'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r: open(out, 'wb').write(r.read())
    except urllib.error.HTTPError as e: sys.exit(f'line {k}: ElevenLabs said {e.code} {e.read()[:300]!r}')
    print('made', out, who[k])
