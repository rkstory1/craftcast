"""pace.py -> voice/NN.mp3 from voice/orig/NN.mp3: silence trimmed at both ends (keeps 60 ms), levelled to
-16 LUFS, and pitched per speaker if project.json voices.<speaker>.pitch is set (1.15 = higher, same speed).
Run it after every new take. Then: transcribe, align.py, timeline.py."""
import json, os, re, subprocess, glob
cfg = json.load(open('project.json')); who = json.load(open('voice/speakers.json'))
for f in sorted(glob.glob('voice/orig/[0-9][0-9].mp3')):
    n = os.path.basename(f)[:2]; v = cfg.get('voices', {}).get(who.get(n, ''), {})
    p = float(v.get('pitch', 1.0)); fx = []
    if abs(p - 1) > .01: fx.append(f'asetrate=44100*{p},aresample=44100,atempo={1 / p:.4f}')
    trim = 'silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse'
    af = ','.join(['aresample=44100', trim] + fx + ['loudnorm=I=-16:TP=-1.5:LRA=11'])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f, '-af', af, '-ar', '44100', '-c:a', 'libmp3lame', '-q:a', '2', f'voice/{n}.mp3'], check=True)
    d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f'voice/{n}.mp3'], capture_output=True, text=True).stdout)
    print(f'{n} {who.get(n, "?"):8s} {d:.2f} s')
