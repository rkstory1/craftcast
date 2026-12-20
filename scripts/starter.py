"""starter.py -> a first cast.json, world.json and shots.json for a NEW short, from voice/speakers.json (script2tts.py).
Run it once after script2tts.py, then est-timeline.py, so the cast gate can build and render before any voice exists:
    ./py script2tts.py && ./py starter.py && ./py est-timeline.py && ./bl tut turn out/cast && ./bl tut faces out/cast
It only fills files that are still empty ({} or no shots); it never overwrites your work (--force to start over).
  cast.json   one villager per speaker, each a different robe colour, standing in a half circle, turned in a little.
              Edit the colours, hats (straw, cap, hood), "kid": true, "apron", "nose_len" after the cast gate.
  world.json  a small village: a square with paths, four houses, trees, a fence, lanterns, sun from the front.
  shots.json  a wide on the first speaker, then a medium close-up on whoever speaks each line. The real shot list
              comes at the shots gate; this one is only so the build runs."""
import json, math, os, sys
FORCE = '--force' in sys.argv
who = json.load(open('voice/speakers.json'))
names = list(dict.fromkeys(who[k] for k in sorted(who, key=int)))


def empty(f, key=None):
    if FORCE or not os.path.exists(f): return True
    d = json.load(open(f))
    return not d or (key and not d.get(key))


ROBES = [('#3f78b5', '#2c5a8a', '#3a3a48'), ('#8e4a7a', '#6a3359', '#4a3440'), ('#5d6b34', '#46522a', '#3a3a30'),
         ('#a8572e', '#7e3f20', '#4a3a30'), ('#6a4f8e', '#4d3868', '#3a3448'), ('#2e8a7a', '#216558', '#34403c')]
SKIN = [('#e8955c', '#d9864e', '#c96f34'), ('#e39a68', '#d48a58', '#c4703a'), ('#b9774a', '#a8693f', '#9a5a30'),
        ('#efa676', '#e09666', '#d07a40'), ('#cf8552', '#c07646', '#b0602c'), ('#e08c58', '#d07e4a', '#bf6a32')]
EYES = ['#0c9a1a', '#1f7fc0', '#0c9a1a', '#7a4a1a', '#2a5ac0', '#0c8a6a']
if empty('cast.json'):
    cast = {}; n = len(names); R = 0.7 if n <= 2 else 1.1
    for i, nm in enumerate(names):
        if n == 1: x, y, fd = 0, 0, 0
        else:
            th = math.radians(180 - 180 * i / (n - 1)) if n == 2 else math.radians(165 - 150 * i / (n - 1))
            x, y = round(R * math.cos(th), 2), round(R * math.sin(th), 2)
            fd = round(math.degrees(math.atan2(-x, y + 3))) % 360      # turned in toward a point in front, so a camera in front sees every face
        r, rd, lg = ROBES[i % 6]; s, sd, ns = SKIN[i % 6]
        cast[nm] = {'robe': r, 'robe_dark': rd, 'belt': '#3a271b', 'skin': s, 'skin_dark': sd, 'nose': ns, 'brow': '#33200f',
                    'eye': EYES[i % 6], 'legs': lg, 'at': [x, y], 'face_dir': fd}
    json.dump(cast, open('cast.json', 'w'), indent=1); print('cast.json:', ', '.join(names))
if empty('world.json'):
    world = {'seed': 3, 'ground': 40, 'hills': True,
             'paths': [[-5, -3, 5, 2], [0, -22, 1, -4], [-22, -1, -6, 0], [6, -1, 22, 0]],
             'houses': [{'at': [-4, 6], 'w': 7, 'd': 5, 'h': 3, 'door': 'S'}, {'at': [8, 4], 'w': 5, 'd': 5, 'h': 3, 'door': 'W'},
                        {'at': [-13, 2], 'w': 5, 'd': 6, 'h': 3, 'door': 'E', 'roof': 'planks'},
                        {'at': [5, -13], 'w': 5, 'd': 5, 'h': 4, 'door': 'N', 'wall': 'cobble'}],
             'trees': [[-8, 12], [6, 12], [-15, -7], [14, -8], [-10, -14], [16, 9], [-17, 10]],
             'fences': [[-6, -6, -2, -6]], 'lanterns': [[-6, 2], [6, 2]],
             'torches': [[-3, 6, 1, 'S'], [1, 6, 1, 'S'], [8, 5, 1, 'W'], [6, -9, 1, 'N']],
             'plants': [[-4.5, -2.5, 'poppy'], [-4, -3.2, 'dandelion'], [4.4, -2.6, 'poppy'], [4.9, -3.1, 'tallgrass'], [-5.2, 2.4, 'tallgrass'], [5.1, 2.2, 'dandelion']],
             'scatter': {'grass': 550, 'flowers': 110, 'clear': [[-5, -4, 5, 3]]}, 'clouds': 20,
             'sun': {'az': -30, 'el': 42}, 'props': []}
    json.dump(world, open('world.json', 'w'), indent=1); print('world.json: a starter village (edit it at the world gate)')
if empty('shots.json', 'shots'):
    shots = [{'at': 0, 'kind': 'wide', 'who': names[0], 'ang': 0, 'push': .1}]
    for k in sorted(who, key=int)[1:] if len(who) > 1 else []:
        shots.append({'at': f'{int(k)}:start', 'kind': 'mcu', 'who': who[k], 'ang': 15})
    json.dump({'shots': shots, 'acts': []}, open('shots.json', 'w'), indent=1); print(f'shots.json: {len(shots)} starter shots')
