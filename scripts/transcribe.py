"""transcribe.py voice/01.mp3 voice/02.mp3 ... -> voice/raw/01.json ...: Whisper's word timings (faster-whisper, local, free).
align.py then reads voice/raw/NN.json and writes voice/NN.json in the script's own spelling.
Pass all lines in ONE call (./py transcribe.py voice/[0-9][0-9].mp3): the model loads once, and the first run
of all downloads it (about 500 MB, about 4 minutes for 13 lines).
MODEL=small.en by default (English); for other languages set MODEL=large-v3-turbo and WLANG=hi, es, de ...
The model downloads once on first use (about 500 MB for small.en)."""
import sys, json, os, subprocess
import numpy as np
from faster_whisper import WhisperModel
lang = os.environ.get("WLANG") or None
m = WhisperModel(os.environ.get('MODEL', 'small.en'), device='cpu', compute_type='int8')
for f in sys.argv[1:]:
    a = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True).stdout, np.float32)
    segs, _ = m.transcribe(a, word_timestamps=True, beam_size=5, language=lang)
    words = [{'text': w.word.strip(), 'start': round(w.start, 3), 'end': round(w.end, 3)} for s in segs for w in s.words]
    d, b = os.path.split(f); os.makedirs(os.path.join(d, 'raw'), exist_ok=True)
    out = os.path.join(d, 'raw', b.rsplit('.', 1)[0] + '.json')
    json.dump(words, open(out, 'w'))
    print('##', f, '->', out, len(words), 'words:', ' '.join(w['text'] for w in words)[:300])
