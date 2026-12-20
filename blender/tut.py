"""tut.py: extra stills for a tutorial or a cast sheet, from the files of the short in the current folder.
blender -b -P tut.py -- MODE OUTDIR
  turn   front, three quarter and side of every character in cast.json, side by side, in the village
  faces  the first character in a close-up: neutral, brow up, angry, shock, blink, talking
  world  the village in stages: ground, + houses and trees, + sun and light, + depth of field"""
import bpy, json, math, os, sys
sys.path.insert(0, os.environ.get('CRAFTCAST_ENGINE', os.path.dirname(os.path.abspath(__file__))))
import cc
from mathutils import Vector

a = sys.argv[sys.argv.index('--') + 1:]; MODE, OUT = a[0], os.path.abspath(a[1]); os.makedirs(OUT, exist_ok=True)
SCALE = int(os.environ.get('SCALE', 100))
cast = json.load(open('cast.json')); world = json.load(open('world.json'))
TL = os.path.join(OUT, '_tl.json'); json.dump({'fps': 24, 'end': 8, 'parts': []}, open(TL, 'w'))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cc.CHARS.clear(); cc.ITEMS.clear(); cc.FX.clear(); cc.SOLID.clear(); cc.IMG.clear(); cc.MATS.clear()


def village(stage=3):
    W = cc.World(world.get('seed', 3)); W.ground(world.get('ground', 40), world.get('hills', True))
    for p in world.get('paths', []): W.path(*p)
    if stage >= 2:
        for h in world.get('houses', []): W.house(h['at'][0], h['at'][1], h.get('w', 5), h.get('d', 5), h.get('h', 3), h.get('door', 'S'))
        for t in world.get('trees', []): W.tree(*t)
        if 'stall' in world: st = world['stall']; W.stall(st['at'][0], st['at'][1], st.get('w', 4), tuple(st.get('awning', ('wool_red', 'wool_white'))))
        for l in world.get('lanterns', []): W.lantern(*l)
        for x, y, z in world.get('hay', []): W.put(x, y, z, 'hay')
        sc = world.get('scatter', {}); clear = sc.get('clear', [])
        W.scatter(sc.get('grass', 500), sc.get('flowers', 100), avoid=lambda x, y: any(p <= x <= r and q <= y <= s for p, q, r, s in clear))
        W.clouds(world.get('clouds', 16))
    W.build()
    if stage >= 3:
        sn = world.get('sun', {}); cc.sun(sn.get('az', -60), sn.get('el', 48), sn.get('energy', 4.0), sn.get('angle', 3.0), fill=sn.get('fill', 1.1))


def camera(pos, tgt, lens=35, fstop=None, focus=None):
    cd = bpy.data.cameras.new('tcam'); cam = bpy.data.objects.new('tcam', cd); bpy.context.scene.collection.objects.link(cam)
    cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 36; cd.lens = lens; cd.clip_start = .05; cd.clip_end = 600
    cam.location = pos; cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    cd.dof.use_dof = fstop is not None
    if fstop: cd.dof.aperture_fstop = fstop; cd.dof.focus_distance = (Vector(focus or tgt) - Vector(pos)).length
    bpy.context.scene.camera = cam
    return cam


def shot(path, frame=1):
    s = bpy.context.scene; s.frame_set(frame); s.render.resolution_percentage = SCALE
    s.render.image_settings.file_format = 'PNG'; s.render.filepath = path; bpy.ops.render.render(write_still=True); print('wrote', path)


if MODE == 'turn':
    for label, ang in (('front', 0), ('three-quarter', 35), ('side', 90)):
        reset(); S = cc.Story(TL); cc.scene(S, samples=16); village(3)
        names = list(cast); xs = [(i - (len(names) - 1) / 2) * 1.25 for i in range(len(names))]
        for n, x in zip(names, xs):
            sp = dict(cast[n]); sp['at'] = [x, 0]; sp['face_dir'] = ang
            c = cc.Char(S, n, sp); c.act(0, face='happy', arms='folded')
        cc.bake_all(S)
        camera((0, -6.2, 1.15), (0, 0, 1.0), lens=36, fstop=5.6, focus=(0, 0, 1.0))
        shot(os.path.join(OUT, f'turn-{label}.png'), 12)

elif MODE == 'faces':
    reset(); S = cc.Story(TL); cc.scene(S, samples=16); village(3)
    n = os.environ.get('WHO', list(cast)[0]); sp = dict(cast[n]); sp['at'] = [0, 0]; sp['face_dir'] = 0
    c = cc.Char(S, n, sp)
    looks = [('neutral', dict(face='neutral')), ('brow-up', dict(face='neutral', brow_up=1.0)), ('angry', dict(face='angry')),
             ('shocked', dict(face='shock')), ('blink', dict(face='neutral', lid=1.0)), ('talking', dict(face='happy', mouth=0.8))]
    for i, (lab, kw) in enumerate(looks): c.act(i + .2, dur=.1, **kw)
    cc.bake_all(S)
    h = c.world_head(0)
    camera((h.x, h.y - 1.25 / c.hs * cc.PXM * (0.8 if c.sp['kid'] else 1.25), h.z + .02), (h.x, h.y, h.z - .05), lens=50, fstop=2.0, focus=(h.x, h.y - .3, h.z))
    for i, (lab, _) in enumerate(looks):
        shot(os.path.join(OUT, f'face-{i + 1}-{lab}.png'), int((i + .7) * 24))

elif MODE == 'world':
    view = ((0.5, -16.5, 7.5), (0, 2.0, 0.5))
    for st, lab in ((1, '1-ground'), (2, '2-houses-trees'), (3, '3-sun-and-light'), (4, '4-dof-off'), (5, '5-dof-on')):
        reset(); S = cc.Story(TL); cc.scene(S, samples=16); village(min(st, 3))
        if st < 3:   # no sun yet: a flat grey sky light so the stage reads as "unlit"
            w = bpy.context.scene.world; bg = w.node_tree.nodes.get('Background')
            for nd in w.node_tree.nodes:
                if nd.type == 'BACKGROUND': nd.inputs[1].default_value = .55
        if st >= 3:
            for n in cast:
                c = cc.Char(S, n, dict(cast[n])); c.act(0, face='happy')
            cc.bake_all(S)
        if st >= 4:
            h = cc.CHARS['son'].world_head(0) if 'son' in cc.CHARS else Vector((0, 0, 1))
            camera((h.x + .9, h.y + 2.3, h.z + .1), (h.x - .7, h.y - 1.8, h.z - .25), lens=45,
                   fstop=1.6 if st == 5 else None, focus=(h.x, h.y + .25, h.z))
        else: camera(view[0], view[1], lens=24)
        shot(os.path.join(OUT, f'world-{lab}.png'), 2)
os.remove(TL) if os.path.exists(TL) else None
