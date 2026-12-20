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
W = cc.build_world(world)

# ---------------------------------------------------------------- cast
C = {n: cc.Char(S, n, spec) for n, spec in cast.items()}
for p in S.tl['parts']:
    if p.get('who') and p['who'] not in C: print(f"WARNING line {p['n']:02d}: speaker '{p['who']}' is not in cast.json (no lip sync)")


def ensure_item(name, sprite, px=None):
    """sprite: a name in cc.SPRITES (emerald rod shovel apple bread ball sword) or inline [[rows...], {"X": "#hex"}]"""
    if name not in cc.ITEMS:
        if px is None: px = {'rod': .05, 'emerald': .032, 'shovel': .07, 'sword': .06}.get(sprite, .04) if isinstance(sprite, str) else .04
        cc.item(name, sprite, px=px)
    return cc.ITEMS[name]


for pr in world.get('props', []):
    ob = ensure_item(pr['name'], pr.get('sprite', pr.get('item')), pr.get('px')); ob.location = pr['at']; ob.rotation_euler = [math.radians(a) for a in pr.get('rot', (0, 0, 0))]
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
        ensure_item(a['hold'], a.get('sprite', a['hold']), a.get('px')); ch.hold(t, a['hold'], a.get('hand', 'r'), a.get('until')); continue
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
# ---------------------------------------------------------------- checks: short shots, OTS over a taller person, blocked faces
cuts = CAM.cuts() + [S.nf / S.fps]
warn = 0
for i, sh in enumerate(CAM.shots):
    d = cuts[i + 1] - cuts[i]
    if d < 0.5: print(f'WARNING shot {i + 1} at {cuts[i]:.2f} s is only {d:.2f} s long (cues on neighbouring words?)'); warn += 1
    if sh.get('kind') == 'ots' and sh.get('over') in C:
        hz = C[sh['over']].world_head(cuts[i]).z - C[sh['who']].world_head(cuts[i]).z
        if hz > .35: print(f"WARNING shot {i + 1}: over-the-shoulder from {sh['over']} onto {sh['who']}, who is {hz:.2f} m shorter: expect only a nose. Use a low or cu instead"); warn += 1
dg = bpy.context.evaluated_depsgraph_get(); scn = bpy.context.scene
SKIP = ('bit', 'item.', 'cloud', 'tallgrass', 'poppy', 'dandelion', 'awning')
for i, sh in enumerate(CAM.shots):
    for u in (.2, .5, .85):
        t = cuts[i] + (cuts[i + 1] - cuts[i]) * u; scn.frame_set(int(round(t * S.fps)) + 1); dg = bpy.context.evaluated_depsgraph_get()
        who = sh.get('focus', sh['who']); o = CAM.cam.matrix_world.translation.copy()
        face = C[who].world_face(t); v = face - o; dist = v.length
        hit, loc, nrm, idx, ob, mat = scn.ray_cast(dg, o, v.normalized(), distance=dist - .12)
        if hit and not ob.name.startswith(who + '.') and ob.name != who and not ob.name.startswith(SKIP) \
                and (sh.get('kind') != 'ots' or not ob.name.startswith(sh.get('over', '#') + '.')):
            print(f"WARNING shot {i + 1} at {t:.2f} s: {who}'s face is hidden by {ob.name.split('.')[0]} ({ob.name}), {(loc - o).length:.2f} m from the lens"); warn += 1
            break
print(f'checks: {warn} warning(s)' if warn else 'checks: no blocked faces, no very short shots')
print(f'BUILD OK: {S.nf} frames, {len(CAM.shots)} shots, average {S.nf / S.fps / len(CAM.shots):.2f} s a shot')
