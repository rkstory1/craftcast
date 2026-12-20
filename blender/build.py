"""build.py: builds scene.blend for the short in the current folder from its files. Run: ./bl build.py
  timeline.json  the voice lines on time (timeline.py), with who speaks each line
  cast.json      the characters (cc.Char spec per name)
  world.json     the village (ground, paths, houses, trees, stall, lanterns, hay, scatter, clouds, sun, props)
  shots.json     "shots": the camera, one entry per cut; "acts": what everyone does, each on a cue word
  extra.py       optional: Python run at the end for anything the files cannot say (gets S, W, CAM, cc)
Lip sync is automatic: each line's speaker moves their mouth with the loudness of voice/NN.mp3."""
import bpy, json, math, os, sys
sys.path.insert(0, os.environ.get('CRAFTCAST_ENGINE', os.path.dirname(os.path.abspath(__file__))))
import cc

S = cc.Story('timeline.json')
S.nf = int(math.ceil((S.end - S.tl.get('sting', 0)) * S.fps))     # the logo sting is added after the render
SC = float(os.environ.get('SCALE_SAMPLES', 0)) or 16
cc.scene(S, samples=int(SC))
cast = json.load(open('cast.json')); world = json.load(open('world.json')); plan = json.load(open('shots.json'))

# ---------------------------------------------------------------- world
W = cc.World(world.get('seed', 3))
W.ground(world.get('ground', 40), world.get('hills', True))
for p in world.get('paths', []): W.path(*p)
for h in world.get('houses', []): W.house(h['at'][0], h['at'][1], h.get('w', 5), h.get('d', 5), h.get('h', 3), h.get('door', 'S'),
                                         h.get('roof', 'dark_planks'), h.get('wall', 'planks'))
for t in world.get('trees', []): W.tree(*t)
if 'stall' in world:
    st = world['stall']; W.stall(st['at'][0], st['at'][1], st.get('w', 4), tuple(st.get('awning', ('wool_red', 'wool_white'))))
for l in world.get('lanterns', []): W.lantern(*l)
for x, y, z in world.get('hay', []): W.put(x, y, z, 'hay')
sc = world.get('scatter', {})
clear = sc.get('clear', [])
W.scatter(sc.get('grass', 500), sc.get('flowers', 100), avoid=lambda x, y: any(a <= x <= c and b <= y <= d for a, b, c, d in clear))
W.clouds(world.get('clouds', 16))
W.build()
sn = world.get('sun', {}); cc.sun(sn.get("az", -60), sn.get("el", 48), sn.get("energy", 4.0), sn.get("angle", 3.0), fill=sn.get("fill", 1.1))
if 'grade' in world: cc.grade(world['grade'])

# ---------------------------------------------------------------- cast
C = {n: cc.Char(S, n, spec) for n, spec in cast.items()}


def ensure_item(name, sprite):
    if name not in cc.ITEMS:
        px = {'rod': .05, 'emerald': .032, 'shovel': .07}.get(sprite, .04)
        cc.item(name, cc.SPRITES[sprite], px=px)
    return cc.ITEMS[name]


for pr in world.get('props', []):
    ob = ensure_item(pr['name'], pr['item']); ob.location = pr['at']; ob.rotation_euler = [math.radians(a) for a in pr.get('rot', (0, 0, 0))]
    if 'until' in pr:
        T = S.times(); hide = T >= S.t(pr['until'])
        for o in [ob] + list(ob.children_recursive):
            if o.type == 'MESH': cc.bake(o, 'hide_render', hide, constant=True)

# ---------------------------------------------------------------- acts (in time order)
for a in sorted(plan.get('acts', []), key=lambda a: S.t(a['at'])):
    t = a['at']
    if 'fx' in a:
        if a['fx'] == 'burst':
            ch = C[a['who']]; tt = S.t(t)
            p = cc.Vector((ch.ch['x'].at(tt), ch.ch['y'].at(tt), 0.12))
            cc.burst(S, t, p, n=a.get('n', 10), seed=int(tt * 100))
        elif a['fx'] == 'shake': cc.shake(S, t, a.get('dur', .25), a.get('amp', 1))
        continue
    ch = C[a['who']]
    if 'walk_to' in a: ch.walk_to(t, a['until'], *a['walk_to']); continue
    if 'face_to' in a: ch.face_to(t, C[a['face_to']], a.get('dur', .25)); continue
    if 'hold' in a:
        ensure_item(a['hold'], a.get('sprite', a['hold'])); ch.hold(t, a['hold'], a.get('hand', 'r'), a.get('until')); continue
    kw = {k: v for k, v in a.items() if k not in ('at', 'who')}
    ch.act(t, **kw)

# ---------------------------------------------------------------- lip sync from the voice
for p in S.tl['parts']:
    if p.get('who') in C: C[p['who']].say(p['n'])

CAM = cc.Camera(S, plan['shots'])
if os.path.exists('extra.py'): exec(open('extra.py').read())
cc.bake_all(S, CAM)
cc.clear_lens(CAM.cam)
bpy.context.scene.frame_end = S.nf
json.dump({'cuts': CAM.cuts(), 'frames': S.nf, 'fps': S.fps}, open('out/cuts.json', 'w'))
cc.save('scene.blend')
print(f'BUILD OK: {S.nf} frames, {len(CAM.shots)} shots, average {S.nf / S.fps / len(CAM.shots):.2f} s a shot')
