"""tut.py: extra stills for a tutorial or a cast sheet, from the files of the short in the current folder.
./bl tut turn out/cast  |  ./bl tut faces out/cast (WHO=name for another character)  |  ./bl tut world out/world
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
    return cc.build_world(world, stage)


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
        names = list(cast); gap = 1.25; xs = [(i - (len(names) - 1) / 2) * gap for i in range(len(names))]
        span = (len(names) - 1) * gap + 1.4; dist = max(6.2, span * 1.08 / (9 / 16))   # everyone and their hats fit the 9:16 width
        for n, x in zip(names, xs):
            sp = dict(cast[n]); sp['at'] = [x, 0]; sp['face_dir'] = ang
            c = cc.Char(S, n, sp); c.act(0, face='happy', arms='folded')
        cc.bake_all(S)
        camera((0, -dist, 1.15), (0, 0, 1.0), lens=36, fstop=5.6, focus=(0, 0, 1.0))
        shot(os.path.join(OUT, f'turn-{label}.png'), 12)

elif MODE == 'faces':
    reset(); S = cc.Story(TL); cc.scene(S, samples=16); village(3)
    n = os.environ.get('WHO', list(cast)[0]); sp = dict(cast[n]); sp['at'] = [0, 0]; sp['face_dir'] = 0; sp['blinks'] = False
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
            n = os.environ.get('WHO', list(cast)[0]); h = cc.CHARS[n].world_head(0)
            a = math.radians(cast[n].get('face_dir', 0)); f = Vector((math.sin(a), -math.cos(a), 0)); sd = Vector((f.y, -f.x, 0))
            camera(h + f * 2.45 + sd * .9 + Vector((0, 0, .1)), h - f * 1.9 - sd * .7 - Vector((0, 0, .25)), lens=45,
                   fstop=1.6 if st == 5 else None, focus=h + f * .25)
        else: camera(view[0], view[1], lens=24)
        shot(os.path.join(OUT, f'world-{lab}.png'), 2)
os.remove(TL) if os.path.exists(TL) else None
