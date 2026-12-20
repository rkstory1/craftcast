"""craftcast engine: runs inside Blender (blender -b -P build.py). Everything a blocky village comedy Short needs:
the timeline (cue words, speakers), pixel textures painted in code, blocky characters with animated faces, a voxel
village, a camera that cuts on words with depth of field, lip sync from the voice, the look and the render settings.

All textures are drawn here with numpy (our own palette, 16 px per block, Closest filtering). Nothing from any game.

A short's build.py does:
    import cc; S = cc.Story('timeline.json'); cc.scene(S); W = cc.World(...); C = cc.Char(S, 'dad', spec) ...
    C.act('3:never', arms='point', face='angry'); cc.Camera(S, shots); cc.bake_all(S); cc.save('scene.blend')
Times are seconds or cue strings: '3:pay' (part 3, first 'pay'), '3:pay#2', '3:pay+0.4', '3:start', '3:end'.
"""
import bpy, json, math, os, random, subprocess
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
PXM = 1.0 / 16          # metres per texture pixel: 16 px per 1 m block
CHARS, ITEMS, FX = {}, {}, []
SOLID = set()          # filled cells of the world (the camera keeps out of them)


def inside(p, m=0.12):
    return any((math.floor(p[0] + dx), math.floor(p[1] + dy), math.floor(p[2] + dz)) in SOLID
               for dx in (-m, m) for dy in (-m, m) for dz in (-m, m))


# ================================================================ time
class Story:
    def __init__(self, path='timeline.json'):
        self.tl = json.load(open(path))
        self.fps = self.tl.get('fps', 24)
        self.end = self.tl['end']
        self.parts = {p['n']: p for p in self.tl['parts']}
        self.nf = int(math.ceil(self.end * self.fps))

    def t(self, c):
        """seconds for a cue: 12.5, '3:pay', '3:pay#2', '3:pay+0.4', '3:start', '3:end'"""
        if isinstance(c, (int, float)): return float(c)
        off = 0.0
        for sign in ('+', '-'):
            if sign in c[1:]:
                c, o = c.rsplit(sign, 1); off = float(o) * (1 if sign == '+' else -1); break
        n, w = c.split(':', 1); p = self.parts[int(n)]
        if w == 'start': return p['start'] + off
        if w == 'end': return p['start'] + p['dur'] + off
        nth = 1
        if '#' in w: w, nth = w.split('#'); nth = int(nth)
        words = w.lower().split(); ws = p['words']
        hits = [i for i in range(len(ws) - len(words) + 1) if [x['w'] for x in ws[i:i + len(words)]] == words]
        if len(hits) < nth: raise KeyError(f'cue not found: {n}:{w}#{nth} in "{" ".join(x["w"] for x in ws)}"')
        return ws[hits[nth - 1]]['s'] + off

    def f(self, c):
        return int(round(self.t(c) * self.fps)) + 1

    def times(self):
        """seconds of every frame (frame 1 = 0 s)"""
        return np.arange(self.nf) / self.fps


# ================================================================ tracks (every animated value is a track)
def _ease(u, kind):
    u = min(max(u, 0.0), 1.0)
    if kind == 'lin': return u
    if kind == 'step': return 1.0 if u >= 1 else 0.0
    if kind == 'out': return 1 - (1 - u) ** 3
    if kind == 'in': return u ** 3
    if kind == 'back':
        c = 2.2; v = u - 1
        return 1 + (c + 1) * v ** 3 + c * v ** 2
    return u * u * (3 - 2 * u)


class Track:
    def __init__(self, v0=0.0):
        self.k = [(-1e9, float(v0), 'io')]

    def at(self, t):
        k = self.k
        if t <= k[0][0]: return k[0][1]
        for i in range(1, len(k)):
            if t <= k[i][0]:
                t0, v0, _ = k[i - 1]; t1, v1, e = k[i]
                return v0 + (v1 - v0) * _ease((t - t0) / max(t1 - t0, 1e-6), e)
        return k[-1][1]

    def set(self, t, v, dur=0.18, ease='io'):
        """from time t, move to v over dur seconds (later keys are kept)"""
        cur = self.at(t)
        self.k = [x for x in self.k if not (t - 1e-6 < x[0] <= t + dur + 1e-6)]
        self.k += [(t, cur, 'io'), (t + max(dur, 1e-3), float(v), ease)]
        self.k.sort(key=lambda x: x[0])

    def hold(self, t0, t1, v, ramp=0.12):
        """v from t0 to t1, then back to what it was"""
        before = self.at(t0); self.set(t0, v, ramp); self.set(t1, before, ramp)


def _fcurves(action):
    if hasattr(action, 'fcurves') and len(getattr(action, 'fcurves', [])): return list(action.fcurves)
    out = []
    for layer in getattr(action, 'layers', []):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', []): out += list(bag.fcurves)
    return out


def bake(owner, path, values, index=-1, constant=False):
    """one key per frame for owner.path (fast: keyframe_points.add + foreach_set)"""
    values = np.asarray(values, dtype=np.float32); n = len(values)
    sub, attr = (owner.path_resolve(path.rsplit('.', 1)[0]), path.rsplit('.', 1)[1]) if '.' in path else (owner, path)
    cur = getattr(sub, attr)
    if index >= 0: cur[index] = values[0]
    else: setattr(sub, attr, bool(values[0]) if isinstance(cur, bool) else type(cur)(values[0]))
    owner.keyframe_insert(path, index=index, frame=1)
    fc = next(f for f in _fcurves(owner.animation_data.action) if f.data_path == path and f.array_index == max(index, 0))
    kp = fc.keyframe_points
    kp.add(n - len(kp))
    co = np.empty(2 * n, np.float32); co[0::2] = np.arange(1, n + 1); co[1::2] = values
    kp.foreach_set('co', co)
    kp.foreach_set('interpolation', [0 if constant else 1] * n)   # CONSTANT or LINEAR
    fc.update()


# ================================================================ pixel textures (numpy -> packed image)
def _rng(name): return np.random.default_rng(abs(hash(name)) % (2 ** 32))


def hexc(c):
    if isinstance(c, str):
        c = c.lstrip('#'); return np.array([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return np.array(c[:3], dtype=float)


def noise_tile(base, w, h, amp=0.06, name='n', speck=0.0, speck_amp=0.12):
    r = _rng(name + str(w) + str(h))
    lum = 1 + r.uniform(-amp, amp, (h, w))
    if speck: lum += (r.random((h, w)) < speck) * r.choice([-1, 1], (h, w)) * speck_amp
    return np.clip(hexc(base)[None, None, :] * lum[..., None], 0, 1)


IMG = {}


def image(name, arr):
    """arr (h, w, 3 or 4) floats 0..1, row 0 at the top -> a packed Blender image (sRGB)"""
    if name in IMG: return IMG[name]
    h, w = arr.shape[:2]
    if arr.shape[2] == 3: arr = np.concatenate([arr, np.ones((h, w, 1))], 2)
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(arr[::-1]).astype(np.float32).ravel())
    img.file_format = 'PNG'
    try: img.pack()
    except Exception:
        os.makedirs('out/tex', exist_ok=True); img.filepath_raw = os.path.abspath(f'out/tex/{name}.png'); img.save()
    IMG[name] = img
    return img


MATS = {}


def pixel_mat(name, img, rough=0.75, spec=0.25, emit=0.0, alpha=False, metal=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name)
    nt = m.node_tree if m.node_tree else (setattr(m, 'use_nodes', True) or m.node_tree)
    N, L = nt.nodes, nt.links
    b = N.get('Principled BSDF')
    tx = N.new('ShaderNodeTexImage'); tx.image = img; tx.interpolation = 'Closest'
    L.new(tx.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    for nm in ('Specular IOR Level', 'Specular'):
        if nm in b.inputs: b.inputs[nm].default_value = spec; break
    if emit:
        L.new(tx.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = emit
    if alpha:
        L.new(tx.outputs['Alpha'], b.inputs['Alpha'])
        try: m.surface_render_method = 'DITHERED'
        except Exception: m.blend_method = 'HASHED'
        if hasattr(m, 'use_transparent_shadow'): m.use_transparent_shadow = True
    MATS[name] = m
    return m


def flat_mat(name, col, rough=0.6, spec=0.3, emit=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name)
    nt = m.node_tree if m.node_tree else (setattr(m, 'use_nodes', True) or m.node_tree)
    b = nt.nodes.get('Principled BSDF'); c = (*_lin(hexc(col)), 1)
    b.inputs['Base Color'].default_value = c; b.inputs['Roughness'].default_value = rough
    for nm in ('Specular IOR Level', 'Specular'):
        if nm in b.inputs: b.inputs[nm].default_value = spec; break
    if emit: b.inputs['Emission Color'].default_value = c; b.inputs['Emission Strength'].default_value = emit
    MATS[name] = m
    return m


def _lin(c):
    c = np.asarray(c, float); return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


# ---------------------------------------------------------------- block textures (16 x 16, our own palette)
def _tile(name):
    r = _rng(name); W = 16
    if name == 'grass_top':
        t = noise_tile('#5fae36', W, W, .09, name, .18, .14)
        t[r.random((W, W)) < .07] *= 1.18
        return t
    if name == 'dirt':
        return noise_tile('#8a5f3c', W, W, .08, name, .22, .2)
    if name == 'grass_side':
        t = noise_tile('#8a5f3c', W, W, .08, name + 'd', .22, .2); g = noise_tile('#5fae36', W, W, .09, name + 'g')
        depth = 3 + (r.random(W) < .45) + (r.random(W) < .25)
        for x in range(W): t[:depth[x], x] = g[:depth[x], x]
        return t
    if name == 'path':
        t = noise_tile('#c9a35f', W, W, .07, name, .2, .1); return t
    if name in ('planks', 'dark_planks'):
        base = '#c08f52' if name == 'planks' else '#7a5432'
        t = noise_tile(base, W, W, .05, name)
        for y in range(W):
            t[y] *= 1 + .05 * math.sin(y * 2.3)
        for row in range(4):
            t[row * 4 + 3] *= .68
            sx = (row * 7 + 3) % 16; t[row * 4:row * 4 + 3, sx] *= .74
        g = r.random((W, W)) < .12; t[g] *= .9
        return np.clip(t, 0, 1)
    if name == 'log_side':
        t = noise_tile('#6b4a2b', W, W, .06, name)
        for x in range(W): t[:, x] *= .82 + .3 * ((x * 5) % 3 == 0) - .1 * ((x * 3) % 4 == 1)
        t[r.random((W, W)) < .1] *= .8
        return np.clip(t, 0, 1)
    if name == 'log_top':
        t = np.zeros((W, W, 3)); y, x = np.mgrid[0:W, 0:W]; d = np.maximum(abs(x - 7.5), abs(y - 7.5))
        t[:] = hexc('#b88a55'); t[(d.astype(int) % 2) == 0] *= .86; t[d > 6.6] = hexc('#6b4a2b')
        return t
    if name == 'cobble':
        t = noise_tile('#8e8e8e', W, W, .05, name)
        pts = r.random((9, 2)) * W; y, x = np.mgrid[0:W, 0:W]
        d = np.stack([np.minimum(np.minimum(abs(x - px), W - abs(x - px)) ** 2 + np.minimum(abs(y - py), W - abs(y - py)) ** 2, 1e9) for px, py in pts])
        s = np.sort(d, 0); edge = (np.sqrt(s[1]) - np.sqrt(s[0])) < 1.1
        shade = 1 + .12 * (np.argmin(d, 0) % 3 - 1)
        t *= shade[..., None]; t[edge] = hexc('#4f4f4f')
        return np.clip(t, 0, 1)
    if name == 'stone_bricks':
        t = noise_tile('#9a9a96', W, W, .05, name)
        for y in range(W):
            if y % 8 == 7: t[y] = hexc('#5c5c5a')
            off = 0 if (y // 8) % 2 == 0 else 8
            t[y, (off + 7) % 16] = hexc('#5c5c5a')
        return t
    if name == 'leaves':
        t = noise_tile('#3f8a2a', W, W, .14, name, .3, .25)
        t[r.random((W, W)) < .12] = hexc('#24521a'); return t
    if name == 'glass':
        t = np.zeros((W, W, 3)); t[:] = hexc('#a9d8ee')
        y, x = np.mgrid[0:W, 0:W]; t[(x + y) % 11 == 3] = hexc('#e8f7ff')
        t[[0, 15], :] = hexc('#dfeef2'); t[:, [0, 15]] = hexc('#dfeef2'); return t
    if name in ('wool_red', 'wool_white', 'wool_yellow', 'wool_blue'):
        col = {'wool_red': '#c8382f', 'wool_white': '#ece8e0', 'wool_yellow': '#f0c23a', 'wool_blue': '#3a6fd0'}[name]
        t = noise_tile(col, W, W, .05, name)
        y, x = np.mgrid[0:W, 0:W]; t[(x * 3 + y * 5) % 7 == 0] *= .9; return t
    if name == 'hay_side':
        t = noise_tile('#d4ab3a', W, W, .09, name)
        for x in range(W): t[:, x] *= .85 + .2 * ((x * 3) % 5 == 0)
        t[[3, 4, 11, 12]] = hexc('#8a5a24'); return np.clip(t, 0, 1)
    if name == 'hay_top':
        t = noise_tile('#d9b341', W, W, .1, name, .3, .15); return t
    if name == 'farmland':
        t = noise_tile('#6b4527', W, W, .07, name)
        t[1::4] *= .78; return t
    raise KeyError(name)


def block_mat(name):
    """a 16 x 16 block surface: grass_top, grass_side, dirt, path, planks, dark_planks, log_side, log_top, cobble,
    stone_bricks, leaves, glass, wool_red/white/yellow/blue, hay_side, hay_top, farmland"""
    rough = {'glass': .08, 'leaves': .8}.get(name, .82)
    spec = {'glass': .9}.get(name, .2)
    return pixel_mat('b_' + name, image('t_' + name, _tile(name)), rough=rough, spec=spec)


BLOCKS = {   # type: (top, side, bottom)
    'grass': ('grass_top', 'grass_side', 'dirt'), 'dirt': ('dirt',) * 3, 'path': ('path', 'dirt', 'dirt'),
    'planks': ('planks',) * 3, 'dark_planks': ('dark_planks',) * 3, 'log': ('log_top', 'log_side', 'log_top'),
    'cobble': ('cobble',) * 3, 'stone_bricks': ('stone_bricks',) * 3, 'leaves': ('leaves',) * 3,
    'glass': ('glass',) * 3, 'wool_red': ('wool_red',) * 3, 'wool_white': ('wool_white',) * 3,
    'wool_yellow': ('wool_yellow',) * 3, 'wool_blue': ('wool_blue',) * 3, 'hay': ('hay_top', 'hay_side', 'hay_top'),
    'farmland': ('farmland', 'dirt', 'dirt'),
}


# ================================================================ meshes
def _face_quads(x0, y0, z0, x1, y1, z1):
    """6 faces, each 4 corners (bottom-left, bottom-right, top-right, top-left as seen from outside)"""
    return {
        'front': [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],     # -Y
        'back': [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)],      # +Y
        'left': [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)],      # -X
        'right': [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],     # +X
        'top': [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],       # +Z
        'bottom': [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)],    # -Z
    }


FACES = ['front', 'back', 'left', 'right', 'top', 'bottom']


def mesh_object(name, verts, faces, uvs, mats, mat_idx, parent=None, loc=(0, 0, 0), smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name='UV'); uvl.data.foreach_set('uv', np.asarray(uvs, np.float32).ravel())
    for m in mats: me.materials.append(m)
    me.polygons.foreach_set('material_index', mat_idx); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if parent: ob.parent = parent
    ob.location = loc
    return ob


def empty(name, parent=None, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e)
    e.empty_display_size = .1
    if parent: e.parent = parent
    e.location = loc
    return e


def cuboid(name, size_px, m_per_px, painter, parent=None, loc=(0, 0, 0), anchor=(0.5, 0.5, 0.0), rough=.7, spec=.25):
    """a textured box. size_px = (w, d, h) in texture pixels, m_per_px = metres per pixel, anchor = where the
    object's origin sits inside the box (0.5, 0.5, 0 = bottom centre; 0.5, 0.5, 1 = top centre).
    painter(face, w, h) -> (h, w, 3) array, row 0 at the top; faces: front back left right top bottom."""
    w, d, h = size_px
    dims = {'front': (w, h), 'back': (w, h), 'left': (d, h), 'right': (d, h), 'top': (w, d), 'bottom': (w, d)}
    T = max(max(a, b) for a, b in dims.values())
    atlas = np.zeros((T, 6 * T, 3))
    for i, f in enumerate(FACES):
        fw, fh = dims[f]; atlas[:fh, i * T:i * T + fw] = painter(f, fw, fh)
    img = image('t_' + name, atlas)
    mat = pixel_mat('m_' + name, img, rough=rough, spec=spec)
    s = m_per_px
    x0, y0, z0 = -anchor[0] * w * s, -anchor[1] * d * s, -anchor[2] * h * s
    q = _face_quads(x0, y0, z0, x0 + w * s, y0 + d * s, z0 + h * s)
    verts, faces, uvs = [], [], []
    for i, f in enumerate(FACES):
        fw, fh = dims[f]; u0, u1 = i * T / (6 * T), (i * T + fw) / (6 * T); v1, v0 = 1.0, 1 - fh / T
        b = len(verts); verts += q[f]; faces.append((b, b + 1, b + 2, b + 3))
        uvs += [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    ob = mesh_object(name, verts, faces, uvs, [mat], [0] * 6, parent, loc)
    bevel(ob, min(BEVEL * s, .3 * min(w, d, h) * s) if BEVEL else 0)
    return ob


BEVEL = 0.3       # rounded edges, in texture pixels of the part (0 = sharp cubes)


def bevel(ob, width, segments=3):
    """weld the box's corners, round its edges and keep the flat faces flat (hardened normals): the highlight line
    along every edge is the strongest 'premium 3D' cue of the genre"""
    if width <= 0: return ob
    import bmesh
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bm.to_mesh(ob.data); bm.free()
    for p in ob.data.polygons: p.use_smooth = True
    m = ob.modifiers.new('bevel', 'BEVEL'); m.width = width; m.segments = segments; m.limit_method = 'NONE'
    m.use_clamp_overlap = True; m.harden_normals = True; m.miter_outer = 'MITER_ARC'
    return ob


def box(name, size, col, parent=None, loc=(0, 0, 0), anchor=(0.5, 0.5, 0.5), rough=.6, emit=0.0, mat=None):
    """a plain coloured box in metres (face features, item voxels, clouds)"""
    w, d, h = size; x0, y0, z0 = -anchor[0] * w, -anchor[1] * d, -anchor[2] * h
    q = _face_quads(x0, y0, z0, x0 + w, y0 + d, z0 + h)
    verts, faces = [], []
    for f in FACES:
        b = len(verts); verts += q[f]; faces.append((b, b + 1, b + 2, b + 3))
    m = mat or flat_mat(f'c_{col}_{rough}_{emit}', col, rough=rough, emit=emit)
    return mesh_object(name, verts, faces, [(0, 0)] * 24, [m], [0] * 6, parent, loc)


# ================================================================ characters
DEFAULT = {
    'skin': '#e8955c', 'skin_dark': '#d9864e', 'nose': '#c96f34', 'robe': '#7a5641', 'robe_dark': '#5e402f',
    'belt': '#3e2a1e', 'legs': '#4a3a30', 'brow': '#4a2a14', 'eye': '#0c9a1a', 'apron': None, 'hat': None,
    'hat_col': '#2f7f86', 'hat_band': '#5a3a22', 'kid': False, 'nose_len': 1.0, 'scale': 1.0,
}

FACE_PRESETS = {   # brow_up, brow_angry, smile, lid, mouth
    'neutral': (0, 0, 0, 0, 0), 'happy': (.5, -.2, 1, .15, 0), 'grin': (.3, 0, 1, .3, .25),
    'angry': (-.5, 1, 0, .25, 0), 'annoyed': (-.3, .6, 0, .4, 0), 'shock': (1, -.3, 0, -.2, .9),
    'sad': (.6, -1, 0, .3, 0), 'plead': (1, -1, 0, -.1, .15), 'smug': (.2, .3, .6, .45, 0),
    'sly': (-.2, .4, .5, .35, 0), 'dazed': (.3, -.6, 0, .55, .3), 'proud': (.6, -.1, 1, .25, 0),
    'whisper': (.1, .3, 0, .2, .1),
}

ARM_PRESETS = {    # fold, right pitch, right out, left pitch, left out   (pitch -90 = straight forward)
    'folded': (1, 0, 0, 0, 0), 'down': (0, 0, 6, 0, 6), 'point': (0, -88, -4, 0, 6), 'raise': (0, -168, 8, 0, 6),
    'cheer': (0, -160, 20, -160, 20), 'pat': (0, -100, -8, 0, 6), 'hold': (0, -55, -14, 0, 6),
    'hold2': (0, -60, -18, -60, -18), 'shrug': (0, -35, 35, -35, 35), 'present': (0, -70, -6, -70, -6),
    'whisper': (0, -118, -38, 0, 6), 'wave': (0, -150, 25, 0, 6), 'fist': (0, -120, 10, -120, 10),
}


class Char:
    """A blocky villager-style character built from textured boxes, facing -Y at rz = 0. Root at the feet.
    spec keys (all optional): skin, skin_dark, nose, robe, robe_dark, belt, legs, brow, eye (hex colours), apron
    (hex or None), hat (None, 'bucket', 'straw', 'cap', 'hood'), hat_col, hat_band, kid (True = big head, small body),
    nose_len, scale, at [x, y], face_dir (degrees, 0 = facing -Y)."""

    def __init__(self, S, name, spec):
        self.S, self.name = S, name
        sp = dict(DEFAULT); sp.update(spec); self.sp = sp
        kid = sp['kid']; sc = sp['scale']
        self.bs = (0.56 if kid else 1.0) * sc * PXM          # body metres per px
        self.hs = (0.80 if kid else 1.0) * sc * PXM          # head metres per px
        self.root = empty(name)
        bs, hs = self.bs, self.hs
        C = lambda k: hexc(sp[k])
        self.neck_z = 22 * bs

        def robe(face, w, h):
            t = noise_tile(sp['robe'], w, h, .07, name + face, .15, .1)
            if face in ('top', 'bottom'): return noise_tile(sp['robe_dark'], w, h, .05, name + face)
            t[0] = C('robe_dark')                                      # collar
            t[7] = C('belt'); t[8] = C('belt') * 1.1                    # belt
            t[-1] = C('robe_dark')                                     # hem
            if face == 'front':
                t[8:, w // 2 - 1 + (w % 2 == 0)] *= .78                # seam
                if sp['apron']:
                    a = noise_tile(sp['apron'], w - 2, h - 6, .05, name + 'apron')
                    t[5:h - 1, 1:w - 1] = a[:h - 6]
                    t[5, 1:w - 1] *= .85
            if face == 'top': t[:] = C('robe_dark')
            return np.clip(t, 0, 1)

        def legs(face, w, h):
            t = noise_tile(sp['legs'], w, h, .08, name + 'leg' + face); t[-1] *= .7; return t

        def arm(face, w, h):
            t = noise_tile(sp['robe'], w, h, .07, name + 'arm' + face)
            if face == 'bottom': return noise_tile(sp['skin'], w, h, .04, name + 'hand')
            t[-3:] = noise_tile(sp['skin'], w, 3, .04, name + 'hand' + face)
            t[-4] = C('robe_dark')
            return t

        def head(face, w, h):
            t = noise_tile(sp['skin'], w, h, .018, name + 'head' + face)
            if face in ('front',):
                t[6:, :] = noise_tile(sp['skin_dark'], w, h - 6, .016, name + 'jaw')   # a shade darker around the mouth
            if face in ('left', 'right'): t[6:, :] *= .96
            if face == 'top': t *= 1.03
            if sp['hat'] == 'hood':
                t[:3] = C('hat_col')
            return np.clip(t, 0, 1)

        self.body = empty(name + '.body', self.root, (0, 0, 0))
        cuboid(name + '.robe', (8, 6, 16), bs, robe, self.body, (0, 0, 6 * bs))
        self.legs = []
        for i, x in enumerate((-2, 2)):
            hip = empty(f'{name}.hip{i}', self.body, (x * bs, 0, 8 * bs))
            cuboid(f'{name}.leg{i}', (4, 4, 8), bs, legs, hip, (0, 0, 0), anchor=(.5, .5, 1))
            self.legs.append(hip)
        # free arms: right arm on -X (the character's right), left arm on +X
        self.arm_r = empty(name + '.armR', self.body, (-6 * bs, 0, 21 * bs))
        self.arm_l = empty(name + '.armL', self.body, (6 * bs, 0, 21 * bs))
        self.hand_r = empty(name + '.handR', self.arm_r, (0, -0.0, -10 * bs))
        self.hand_l = empty(name + '.handL', self.arm_l, (0, -0.0, -10 * bs))
        self.arm_meshes = [cuboid(name + '.armRb', (4, 4, 11), bs, arm, self.arm_r, anchor=(.5, .5, 1)),
                           cuboid(name + '.armLb', (4, 4, 11), bs, arm, self.arm_l, anchor=(.5, .5, 1))]
        # folded arms: two sleeves angled forward and a bar across the chest
        self.fold = empty(name + '.fold', self.body)
        for i, x in enumerate((-6, 6)):
            sl = cuboid(f'{name}.sleeve{i}', (4, 4, 8), bs, arm if False else (lambda f, w, h, _n=i: noise_tile(sp['robe'], w, h, .07, name + 'sl' + f)),
                        self.fold, (x * bs, 0, 21 * bs), anchor=(.5, .5, 1))
            sl.rotation_euler = (math.radians(-48), 0, 0)
        def bar(face, w, h):
            t = noise_tile(sp['robe'], w, h, .07, name + 'bar' + face)
            if face == 'front': t[:, :2] = noise_tile(sp['skin'], 2, h, .04, name + 'hb1'); t[:, -2:] = noise_tile(sp['skin'], 2, h, .04, name + 'hb2')
            return t
        cuboid(name + '.bar', (12, 4, 4), bs, bar, self.fold, (0, -7.4 * bs, 14.6 * bs), anchor=(.5, .5, .5))
        # head
        self.head = empty(name + '.head', self.body, (0, 0, self.neck_z))
        cuboid(name + '.skull', (8, 8, 10), hs, head, self.head)
        self._face(sp)
        if sp['hat']: self._hat(sp)
        # state
        a0 = sp.get('at', [0, 0]); r0 = sp.get('face_dir', 0)
        self.ch = {k: Track(v) for k, v in dict(
            x=a0[0], y=a0[1], z=0, rz=r0, lean=0, squash=1, ht=0, htilt=0, hnod=0,
            brow_up=0, brow_angry=0, eye_x=0, eye_y=0, lid=0, mouth=0, smile=0,
            fold=1, rp=0, ro=6, lp=0, lo=6, rpat=0, walk=0).items()}
        self.talk = None          # per-frame mouth from the voice
        self.items = []
        CHARS[name] = self

    # -------------------------------------------------------- face parts
    def _face(self, sp):
        hs = self.hs; y = -4 * hs; n = self.name
        k = 0.0016 / (PXM / hs)   # layer step, metres
        self.eyes, self.irises, self.lids = [], [], []
        for i, x in enumerate((-1.75, 1.75)):
            e = empty(f'{n}.eye{i}', self.head, (x * hs, y, 5.55 * hs))
            box(f'{n}.white{i}', (2.1 * hs, .002, 1.45 * hs), '#f4ead6', e, (0, -k, 0), rough=.35, emit=.4)
            ir = empty(f'{n}.irisP{i}', e, (0, 0, 0))
            box(f'{n}.iris{i}', (1.1 * hs, .002, 1.3 * hs), sp['eye'], ir, (0.3 * hs * (1 if x < 0 else -1), -2 * k, -.04 * hs), rough=.3, emit=.15)
            lid = empty(f'{n}.lidP{i}', e, (0, -3.3 * k, .76 * hs))
            lc = '#%02x%02x%02x' % tuple(int(v * 255 * .9) for v in hexc(sp['skin']))     # a shade darker, like a lid
            box(f'{n}.lid{i}', (2.3 * hs, .002, 1.55 * hs), lc, lid, (0, 0, 0), anchor=(.5, .5, 1), rough=.7)
            self.eyes.append(e); self.irises.append(ir); self.lids.append(lid)
        self.brows = []
        for i, x in enumerate((-1.75, 1.75)):
            b = empty(f'{n}.browP{i}', self.head, (x * hs, y, 7.35 * hs))
            box(f'{n}.brow{i}', (3.6 * hs, .45 * hs, .78 * hs), sp['brow'], b, (0, -.22 * hs, 0), rough=.7)
            self.brows.append(b)
        L = sp['nose_len']
        cuboid(n + '.nose', (2, 2, 4), hs, lambda f, w, h: noise_tile(sp['nose'], w, h, .04, n + 'nose' + f) * (1.0 if f in ('front', 'top') else .93),
               self.head, (0, y - 1 * hs, (5.0 - 4 * L) * hs), anchor=(.5, .5, 0)).scale = (1, 1, L)
        self.mouth = empty(n + '.mouth', self.head, (0, y, 3.05 * hs))
        self.mouth_in = box(n + '.mouthIn', (4.6 * hs, .002, 1.0 * hs), '#4a1410', self.mouth, (0, -k, 0), anchor=(.5, .5, 1), rough=.6)
        self.teeth = empty(n + '.teethP', self.mouth, (0, -2 * k, 0))
        box(n + '.teeth', (4.4 * hs, .002, .42 * hs), '#f6f3ea', self.teeth, (0, 0, 0), anchor=(.5, .5, 1), rough=.35)
        self.tongue = box(n + '.tongue', (2.8 * hs, .002, .38 * hs), '#b8433a', self.mouth_in, (0, -.5 * k, -1.0 * hs), anchor=(.5, .5, 0), rough=.5)

    def _hat(self, sp):
        hs = self.hs; n = self.name; t = sp['hat']
        pc = lambda col, tag: (lambda f, w, h: noise_tile(col, w, h, .07, n + tag + f))
        if t == 'bucket':
            cuboid(n + '.hatCrown', (9, 9, 3), hs, lambda f, w, h: (lambda a: (a.__setitem__(slice(-1, None), hexc(sp['hat_band'])) or a))(noise_tile(sp['hat_col'], w, h, .07, n + 'hc' + f)),
                   self.head, (0, 0, 10 * hs))
            cuboid(n + '.hatBrim', (12, 12, 1), hs, pc(sp['hat_col'], 'hb'), self.head, (0, 0, 9.7 * hs))
        elif t == 'straw':
            cuboid(n + '.hatCrown', (9, 9, 3), hs, pc('#e3c15a', 'sc'), self.head, (0, 0, 10 * hs))
            cuboid(n + '.hatBrim', (14, 14, 1), hs, pc('#d9b44a', 'sb'), self.head, (0, 0, 9.8 * hs))
        elif t == 'cap':
            cuboid(n + '.hatCrown', (9, 9, 2), hs, pc(sp['hat_col'], 'cc'), self.head, (0, 0, 9.6 * hs))
            cuboid(n + '.hatBill', (8, 4, 1), hs, pc(sp['hat_col'], 'cb'), self.head, (0, -5.5 * hs, 9.6 * hs))
        elif t == 'hood':
            cuboid(n + '.hood', (9, 9, 4), hs, pc(sp['hat_col'], 'hd'), self.head, (0, .4 * hs, 7.6 * hs))

    # -------------------------------------------------------- acting
    def act(self, t, dur=0.16, face=None, arms=None, ease='out', **ch):
        """at time t: face preset, arm preset, and any channel: x y z rz lean squash ht htilt hnod brow_up
        brow_angry eye_x eye_y lid mouth smile walk. Channel values: number, or (value, dur, ease)."""
        t = self.S.t(t)
        if face:
            bu, ba, sm, ld, mo = FACE_PRESETS[face]
            for k, v in (('brow_up', bu), ('brow_angry', ba), ('smile', sm), ('lid', ld), ('mouth', mo)):
                self.ch[k].set(t, v, dur, ease)
        if arms:
            fo, rp, ro, lp, lo = ARM_PRESETS[arms]
            self.ch['fold'].set(t, fo, 0.001, 'step')
            for k, v in (('rp', rp), ('ro', ro), ('lp', lp), ('lo', lo)):
                self.ch[k].set(t, v, dur * 1.4, 'back' if not fo else ease)
        for k, v in ch.items():
            if isinstance(v, (tuple, list)): self.ch[k].set(t, v[0], v[1], v[2] if len(v) > 2 else ease)
            else: self.ch[k].set(t, v, dur, ease)
        return self

    def face_to(self, t, other, dur=0.25):
        """turn the whole body toward another character (or a point) at time t"""
        t = self.S.t(t); ox, oy = (other.ch['x'].at(t), other.ch['y'].at(t)) if isinstance(other, Char) else other
        dx, dy = ox - self.ch['x'].at(t), oy - self.ch['y'].at(t)
        a = math.degrees(math.atan2(dx, -dy)); cur = self.ch['rz'].at(t)
        a = cur + ((a - cur + 180) % 360 - 180)
        self.ch['rz'].set(t, a, dur, 'io')

    def walk_to(self, t0, t1, x, y):
        t0, t1 = self.S.t(t0), self.S.t(t1)
        self.ch['x'].set(t0, x, t1 - t0, 'lin'); self.ch['y'].set(t0, y, t1 - t0, 'lin')
        self.ch['walk'].set(t0, 1, .1); self.ch['walk'].set(t1, 0, .1)

    def hold(self, t, item, hand='r', until=None):
        """show an item in a hand from t (until another time)"""
        self.items.append((self.S.t(t), self.S.t(until) if until is not None else 1e9, item, hand))

    def say(self, part, gain=1.0):
        """lip sync: the mouth follows the loudness of voice/NN.mp3 placed at the part's start"""
        p = self.S.parts[part]; f = f"voice/{part:02d}.mp3"
        if self.talk is None: self.talk = np.zeros(self.S.nf)
        if not os.path.exists(f):            # no voice yet (estimated timeline): flap the mouth on each word
            for w in p.get('words', []):
                i0, i1 = int(w['s'] * self.S.fps), int(w['e'] * self.S.fps)
                for i in range(i0, min(i1, self.S.nf)): self.talk[i] = max(self.talk[i], .35 + .45 * abs(math.sin((i - i0) * 1.3)))
            return
        a = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '8000', '-f', 'f32le', '-'],
                                         capture_output=True).stdout, np.float32)
        hop = 8000 / self.S.fps; n = int(len(a) / hop)
        env = np.array([np.sqrt((a[int(i * hop):int((i + 2) * hop)] ** 2).mean() + 1e-12) for i in range(n)])
        env = env / (np.percentile(env, 92) + 1e-6)
        m = np.clip((env - .12) / .75, 0, 1) ** .8 * gain
        if self.talk is None: self.talk = np.zeros(self.S.nf)
        i0 = int(round(p['start'] * self.S.fps))
        seg = self.talk[i0:i0 + n]; seg[:] = np.maximum(seg, m[:len(seg)])

    # -------------------------------------------------------- evaluate and bake
    def _head_mat(self, t):
        g = {k: self.ch[k].at(t) for k in ('x', 'y', 'z', 'rz', 'lean', 'squash', 'ht', 'hnod')}
        Rb = Matrix.Rotation(math.radians(g['rz']), 3, 'Z') @ Matrix.Rotation(math.radians(g['lean']), 3, 'X')
        Rh = Rb @ Matrix.Rotation(math.radians(g['ht']), 3, 'Z') @ Matrix.Rotation(math.radians(g['hnod']), 3, 'X')
        neck = Vector((g['x'], g['y'], g['z'])) + Rb @ Vector((0, 0, self.neck_z * g['squash']))
        return neck, Rh

    def world_head(self, t):
        """head centre in world space (for cameras), following lean, squash, nod and turn"""
        neck, Rh = self._head_mat(t)
        return neck + Rh @ Vector((0, 0, 5 * self.hs))

    def world_face(self, t):
        """the front of the face (where the focus goes)"""
        neck, Rh = self._head_mat(t)
        return neck + Rh @ Vector((0, -4.5 * self.hs, 5 * self.hs))

    def forward(self, t):
        a = math.radians(self.ch['rz'].at(t)); return Vector((math.sin(a), -math.cos(a), 0))

    def bake(self):
        S = self.S; T = S.times(); n = S.nf; fps = S.fps
        V = {k: np.array([tr.at(t) for t in T]) for k, tr in self.ch.items()}
        r = random.Random(hash(self.name) % 1000)
        # idle life: breathing, slight sway, blinks, eye darts
        breathe = 1 + .006 * np.sin(T * 2.1 + r.random() * 6)
        sway = 1.2 * np.sin(T * .9 + r.random() * 6)
        blink = np.zeros(n); t = r.uniform(.6, 2.0) if self.sp.get('blinks', True) else S.end + 1
        while t < S.end:
            i = int(t * fps); blink[i:i + 2] = 1; blink[i + 2:i + 3] = .5; t += r.uniform(2.2, 4.2)
        talk = self.talk if self.talk is not None else np.zeros(n)
        talk_s = np.convolve(talk, [.25, .5, .25], 'same')
        # while talking: the head bobs on the syllables, tilts and turns a little, the body sways (a new lean each line)
        win = max(int(fps * .45), 1); talk_l = np.convolve(talk, np.ones(win) / win, 'same'); talk_l = np.clip(talk_l * 1.6, 0, 1)
        ph = r.random() * 6
        t_tilt = talk_l * (5.0 * np.sin(T * 1.6 + ph) + 2.0 * np.sin(T * 3.7 + ph * 2))
        t_turn = talk_l * 4.0 * np.sin(T * 1.1 + ph * 3)
        t_bob = talk_l * 3.0 * np.abs(np.sin(T * 6.5 + ph))
        t_sway = talk_l * 2.5 * np.sin(T * 1.3 + ph)
        # walk: legs swing by distance travelled
        dist = np.concatenate([[0], np.cumsum(np.hypot(np.diff(V['x']), np.diff(V['y'])))])
        stride = np.sin(dist / (0.55 * self.bs / PXM) * math.pi) * 32 * np.clip(V['walk'], 0, 1)
        bob = np.abs(np.sin(dist / (0.55 * self.bs / PXM) * math.pi)) * .04 * np.clip(V['walk'], 0, 1) * self.bs / PXM
        rt = self.root
        bake(rt, 'location', V['x'], 0); bake(rt, 'location', V['y'], 1); bake(rt, 'location', V['z'] + bob, 2)
        bake(rt, 'rotation_euler', np.radians(V['rz'] + t_sway), 2)
        bake(self.body, 'rotation_euler', np.radians(V['lean'] + t_bob * .3), 0)
        sq = V['squash'] * breathe
        bake(self.body, 'scale', sq, 2); bake(self.body, 'scale', 1 / np.sqrt(np.maximum(sq, .2)), 0); bake(self.body, 'scale', 1 / np.sqrt(np.maximum(sq, .2)), 1)
        bake(self.head, 'rotation_euler', np.radians(V['hnod'] + talk_s * 3.5 + t_bob), 0)
        bake(self.head, 'rotation_euler', np.radians(V['htilt'] + sway * .6 + t_tilt), 1)
        bake(self.head, 'rotation_euler', np.radians(V['ht'] + sway + t_turn), 2)
        hs = self.hs
        for i, b in enumerate(self.brows):
            sgn = 1 if i == 0 else -1     # brow 0 is on -X (the character's right)
            bake(b, 'location', 7.35 * hs + V['brow_up'] * .75 * hs + talk_s * .25 * hs, 2)
            bake(b, 'rotation_euler', np.radians(sgn * V['brow_angry'] * 16), 1)
        for i, ir in enumerate(self.irises):
            bake(ir, 'location', V['eye_x'] * .45 * hs, 0); bake(ir, 'location', V['eye_y'] * .2 * hs, 2)
        lid = np.clip(np.maximum(V['lid'], blink), 0, 1)
        for i, l in enumerate(self.lids):
            bake(l, 'scale', np.maximum(lid, .001), 2)
        mo = np.clip(np.maximum(V['mouth'], talk_s), 0, 1)
        bake(self.mouth_in, 'scale', np.maximum(.05 + mo * 1.45, .001) * (mo > .02) + .001, 2)
        bake(self.mouth_in, 'scale', 0.6 + .4 * np.maximum(mo, V['smile']), 0)
        bake(self.teeth, 'scale', np.where((mo > .02) | (V['smile'] > .3), 1, .001), 2)
        bake(self.teeth, 'scale', 0.7 + .3 * np.maximum(mo, V['smile']), 0)
        bake(self.tongue, 'scale', np.where(mo > .35, 1, .001), 2)
        bake(self.mouth, 'location', 3.05 * hs + V['smile'] * .25 * hs, 2)
        # arms
        fold = V['fold'] > .5
        for ob in self.fold.children_recursive + [self.fold]:
            if ob.type == 'MESH': bake(ob, 'hide_render', fold < .5, constant=True)
        for ob in self.arm_meshes: bake(ob, 'hide_render', fold, constant=True)
        pat = V['rpat']
        bake(self.arm_r, 'rotation_euler', np.radians(V['rp'] + pat * 22 * np.sin(np.maximum(T, 0) * 2 * math.pi * 4.2) ** 2), 0)
        bake(self.arm_r, 'rotation_euler', np.radians(-V['ro']), 1)
        bake(self.arm_l, 'rotation_euler', np.radians(V['lp']), 0)
        bake(self.arm_l, 'rotation_euler', np.radians(V['lo']), 1)
        for i, hip in enumerate(self.legs):
            bake(hip, 'rotation_euler', np.radians(stride * (1 if i else -1)), 0)
        # held items
        for it in set(x[2] for x in self.items):
            ob = ITEMS[it]
            show = np.zeros(n, bool)
            for t0, t1, name, hand in self.items:
                if name == it: show |= (T >= t0) & (T < t1)
            hand = next(h for _, _, nm, h in self.items if nm == it)
            ob.parent = self.hand_r if hand == 'r' else self.hand_l
            t0 = next(a for a, _, nm, _ in self.items if nm == it)
            pitch = self.ch['rp' if hand == 'r' else 'lp'].at(t0 + .3)
            ob.location = (0, -2.6 * self.bs, -0.5 * self.bs); ob.rotation_euler = (-math.radians(pitch), 0, 0)
            for o in [ob] + list(ob.children_recursive):
                if o.type == 'MESH': bake(o, 'hide_render', ~show, constant=True)
        self.V = V


# ================================================================ items: pixel sprites extruded to voxels
SPRITES = {
    'emerald': (['....GG....', '...GLLG...', '..GLLGGG..', '.GLGGGGDG.', 'GLGGGGGGDG', 'GGGGGGGGDG', '.GGGGGGDG.',
                 '..GGGGDG..', '...GDDG...', '....GG....'], {'G': '#22c55a', 'L': '#a8f5b8', 'D': '#127a38'}),
    'rod': (['..............SS', '.............S.s', '............S..s', '...........B...s', '..........B....s',
             '.........B.....s', '........B......s', '.......B.......s', '......B........s', '.....B.........s',
             '....B..........s', '...B...........s', '..B............H', '.B..............', 'B...............'],
            {'B': '#7a5232', 'S': '#5a3a22', 's': '#e8e8e8', 'H': '#9aa0a6'}),
    'shovel': (['.....III', '....IIII', '....IIII', '...BII..', '..B.....', '.B......', 'B.......'],
               {'I': '#c9ced4', 'B': '#7a5232'}),
    'apple': (['....S...', '...SL...', '.RRRSRR.', 'RRWRRRRR', 'RWRRRRRR', 'RRRRRRRD', 'RRRRRRDD', '.RRRRDD.', '..RRDD..'],
              {'S': '#5a3a22', 'L': '#4caf3a', 'R': '#d8322a', 'W': '#ff9a8a', 'D': '#9a1e18'}),
    'bread': (['..CCCCCC..', '.CLCCLCCC.', 'CCCLCCCLCC', 'CCCCCCCCCC', '.DDDDDDDD.'],
              {'C': '#c98a3a', 'L': '#f0c070', 'D': '#8a5a22'}),
    'ball': (['..RRRR..', '.RWWRRR.', 'RWRRRRRR', 'RRRRYYYR', 'RRRYYYRR', 'RRRRRRRR', '.RRRRRD.', '..RRDD..'],
             {'R': '#e0403a', 'W': '#ffd0c0', 'Y': '#ffe14a', 'D': '#a02420'}),
    'sword': (['.......II', '......IWI', '.....IWI.', '....IWI..', '.G.IWI...', '..GWI....', '..BG.....', '.B..G....', 'B........'],
              {'I': '#c9ced4', 'W': '#f4f6f8', 'G': '#c8a030', 'B': '#7a5232'}),
}


def sprite_of(spec):
    """a sprite from a name in SPRITES or an inline [rows, palette] from the JSON files"""
    if isinstance(spec, str): return SPRITES[spec]
    return (list(spec[0]), dict(spec[1]))


def item(name, sprite=None, px=0.032, depth=1):
    """a pixel sprite (rows of characters + palette) as a voxel object, centred, facing -Y"""
    rows, pal = sprite_of(sprite) if sprite is not None else SPRITES[name]
    h, w = len(rows), max(len(r) for r in rows)
    root = empty('item.' + name)
    for ch, col in pal.items():
        verts, faces = [], []
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != ch: continue
                x0, z0 = (i - w / 2) * px, (h / 2 - j - 1) * px
                q = _face_quads(x0, -depth * px / 2, z0, x0 + px, depth * px / 2, z0 + px)
                for f in FACES:
                    b = len(verts); verts += q[f]; faces.append((b, b + 1, b + 2, b + 3))
        if verts:
            mesh_object(f'item.{name}.{ch}', verts, faces, [(0, 0)] * len(verts), [flat_mat('i_' + col, col, rough=.45, spec=.5)],
                        [0] * len(faces), root)
    ITEMS[name] = root
    return root


# ================================================================ world: voxels
class World:
    """A voxel village. Blocks are 1 m cubes on integer cells (x, y, z); the ground top is z = 0.
    Only faces next to air are built, one mesh for all blocks, our own 16 px textures."""

    def __init__(self, seed=3):
        self.cells = {}; self.r = random.Random(seed); self.deco = []

    def put(self, x, y, z, t): self.cells[(x, y, z)] = t

    def fill(self, x0, y0, z0, x1, y1, z1, t):
        for x in range(min(x0, x1), max(x0, x1) + 1):
            for y in range(min(y0, y1), max(y0, y1) + 1):
                for z in range(min(z0, z1), max(z0, z1) + 1): self.cells[(x, y, z)] = t

    def ground(self, R=40, hills=True):
        for x in range(-R, R):
            for y in range(-R, R): self.put(x, y, -1, 'grass')
        if hills:
            r = self.r
            for _ in range(14):
                cx, cy = r.choice([-1, 1]) * r.randint(22, 36), r.choice([-1, 1]) * r.randint(22, 36)
                hgt, rad = r.randint(2, 6), r.randint(5, 9)
                for x in range(cx - rad, cx + rad):
                    for y in range(cy - rad, cy + rad):
                        d = math.hypot(x - cx, y - cy) / rad
                        hh = int(hgt * (1 - d * d))
                        for z in range(0, hh): self.put(x, y, z, 'grass' if z == hh - 1 else 'dirt')

    def path(self, x0, y0, x1, y1):
        for x in range(min(x0, x1), max(x0, x1) + 1):
            for y in range(min(y0, y1), max(y0, y1) + 1): self.put(x, y, -1, 'path')

    def house(self, x0, y0, w=5, d=5, h=3, door='S', roof='dark_planks', wall='planks'):
        """cobble base, plank walls with log corners, glass windows, a door gap, a stepped roof"""
        x1, y1 = x0 + w - 1, y0 + d - 1
        self.fill(x0, y0, 0, x1, y1, 0, 'cobble')
        for z in range(1, h + 1):
            for x in range(x0, x1 + 1):
                for y in (y0, y1): self.put(x, y, z, wall)
            for y in range(y0, y1 + 1):
                for x in (x0, x1): self.put(x, y, z, wall)
        for (x, y) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)): self.fill(x, y, 0, x, y, h, 'log')
        self.fill(x0 + 1, y0 + 1, 0, x1 - 1, y1 - 1, h, 'air')
        for x in range(x0 + 1, x1):          # windows
            if (x - x0) % 2 == 1 and x != (x0 + x1) // 2:
                self.put(x, y0, 2, 'glass'); self.put(x, y1, 2, 'glass')
        for y in range(y0 + 1, y1):
            if (y - y0) % 2 == 1: self.put(x0, y, 2, 'glass'); self.put(x1, y, 2, 'glass')
        mx, my = (x0 + x1) // 2, (y0 + y1) // 2
        dx, dy = {'S': (mx, y0), 'N': (mx, y1), 'W': (x0, my), 'E': (x1, my)}[door]
        self.put(dx, dy, 1, 'air'); self.put(dx, dy, 2, 'air')
        self.deco.append(('door', dx, dy, door))
        for k in range((w + 1) // 2 + 1):     # stepped roof along x
            z = h + 1 + k
            if x0 - 1 + k > x1 + 1 - k: break
            for y in range(y0 - 1, y1 + 2):
                self.put(x0 - 1 + k, y, z, roof); self.put(x1 + 1 - k, y, z, roof)
            if k > 0:
                for y in (y0, y1):
                    for x in range(x0 + k, x1 - k + 1): self.put(x, y, z, wall)
        return (x0, y0, x1, y1)

    def tree(self, x, y, h=None):
        r = self.r; h = h or r.randint(4, 6)
        self.fill(x, y, 0, x, y, h - 1, 'log')
        for z in range(h - 2, h + 2):
            rad = 2 if z < h else 1
            for i in range(x - rad, x + rad + 1):
                for j in range(y - rad, y + rad + 1):
                    if (i, j, z) in self.cells: continue
                    if abs(i - x) == rad and abs(j - y) == rad and r.random() < .6: continue
                    self.put(i, j, z, 'leaves')

    def stall(self, x0, y0, w=4, awning=('wool_red', 'wool_white')):
        """a market stall: a plank counter (front row y0), log posts, a striped awning (thin, sloped)"""
        self.fill(x0, y0, 0, x0 + w - 1, y0, 0, 'planks')
        for x in (x0, x0 + w - 1):
            self.fill(x, y0, 1, x, y0, 2, 'log'); self.fill(x, y0 + 2, 0, x, y0 + 2, 2, 'log')
        self.deco.append(('awning', x0, y0, w, awning))

    def fence(self, x0, y0, x1, y1, z=0):
        """a wooden fence along a straight line of cells (posts and two rails); not a solid block"""
        n = max(abs(x1 - x0), abs(y1 - y0))
        cells = [(round(x0 + (x1 - x0) * i / max(n, 1)), round(y0 + (y1 - y0) * i / max(n, 1))) for i in range(n + 1)]
        self.deco.append(('fence', cells, z))

    def lantern(self, x, y, z=0, post=True):
        if post: self.fill(x, y, z, x, y, z + 1, 'log')
        self.deco.append(('lantern', x, y, z + (2 if post else 0)))

    def scatter(self, n_grass=500, n_flowers=90, avoid=None, R=24):
        r = self.r; avoid = avoid or (lambda x, y: False)
        for kind, n in (('tallgrass', n_grass), ('poppy', n_flowers // 2), ('dandelion', n_flowers // 2)):
            k = 0
            while k < n:
                x, y = r.uniform(-R, R), r.uniform(-R, R); cx, cy = math.floor(x), math.floor(y)
                if self.cells.get((cx, cy, -1)) != 'grass' or (cx, cy, 0) in self.cells or avoid(x, y): continue
                self.deco.append((kind, x, y, 0)); k += 1

    def clouds(self, n=16, z=42):
        """a layer of flat blocky cloud slabs (cells of 4 m, 1.6 m thick), shaded a little underneath. n = how cloudy
        (16 is a fair day, 0 = clear sky)"""
        if n > 0: self.deco.append(('cloudlayer', self.r.randint(0, 9999), z, min(n / 40, .6)))

    # ------------------------------------------------------------ build
    def build(self):
        solid = {k for k, v in self.cells.items() if v != 'air'}
        SOLID.clear(); SOLID.update(solid)
        names = sorted({tex for k in solid for tex in BLOCKS[self.cells[k]]})
        mi = {n: i for i, n in enumerate(names)}
        verts, faces, uvs, mats = [], [], [], []
        dirs = {'front': (0, -1, 0), 'back': (0, 1, 0), 'left': (-1, 0, 0), 'right': (1, 0, 0), 'top': (0, 0, 1), 'bottom': (0, 0, -1)}
        r = random.Random(7)
        for (x, y, z) in solid:
            t = self.cells[(x, y, z)]; top, side, bot = BLOCKS[t]
            if z == -1 and t in ('grass', 'path') and all((x + a, y + b, -1) in solid for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                fl = ['top']                 # flat ground: only the top face matters
            else: fl = FACES
            q = _face_quads(x, y, z, x + 1, y + 1, z + 1)
            for f in fl:
                dx, dy, dz = dirs[f]
                nb = (x + dx, y + dy, z + dz)
                if nb in solid and self.cells[nb] not in ('glass', 'leaves') and not (t == 'glass'): continue
                if f == 'bottom' and z == -1: continue
                b = len(verts); verts += q[f]; faces.append((b, b + 1, b + 2, b + 3))
                tex = top if f == 'top' else bot if f == 'bottom' else side
                uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
                if f in ('top', 'bottom') and tex in ('grass_top', 'path', 'dirt', 'leaves', 'cobble'):
                    k = r.randint(0, 3); uv = uv[k:] + uv[:k]
                uvs += uv; mats.append(mi[tex])
        ob = mesh_object('world', verts, faces, uvs, [block_mat(n) for n in names], mats)
        self._deco()
        return ob

    def _deco(self):
        r = random.Random(11)
        for d in self.deco:
            k = d[0]
            if k in ('tallgrass', 'poppy', 'dandelion'): _plant(k, d[1], d[2], r)
            elif k == 'lantern': _lantern(d[1], d[2], d[3])
            elif k == 'awning': _awning(*d[1:])
            elif k == 'cloudlayer': _cloud_layer(*d[1:])
            elif k == 'torch': _torch(*d[1:])
            elif k == 'cloud':
                _, x, y, z, a, b = d
                cl = box(f'cloud{len(bpy.data.objects)}', (a, b, 1.2), '#ffffff', None, (x, y, z), rough=1, emit=.9)
                cl.visible_shadow = False; cl.visible_diffuse = False
            elif k == 'door': _door(*d[1:])
            elif k == 'fence': _fence(*d[1:])


def _plant_tex(kind):
    W = 16; t = np.zeros((W, W, 4)); r = _rng(kind)
    if kind == 'tallgrass':
        for i in range(9):
            x = int(r.integers(1, 15)); hgt = int(r.integers(7, 16)); col = hexc('#4f9c2c') * r.uniform(.8, 1.2)
            for j in range(hgt):
                xx = min(max(x + int(round(math.sin(j * .4 + i) * .8)), 0), 15)
                t[W - 1 - j, xx, :3] = np.clip(col * (.75 + .35 * j / hgt), 0, 1); t[W - 1 - j, xx, 3] = 1
    else:
        stem = hexc('#3f8a2a')
        for j in range(9): t[W - 1 - j, 7, :3] = stem; t[W - 1 - j, 7, 3] = 1
        t[11, 6, :3] = stem; t[11, 6, 3] = 1; t[12, 8, :3] = stem; t[12, 8, 3] = 1
        col = hexc('#d8322a' if kind == 'poppy' else '#f2cf2a')
        for (a, b) in ((5, 6), (5, 7), (5, 8), (6, 6), (6, 7), (6, 8), (4, 7), (7, 7)):
            t[a, b, :3] = col; t[a, b, 3] = 1
        t[6, 7, :3] = hexc('#2a1a10' if kind == 'poppy' else '#c08a10')
    return t


def _plant(kind, x, y, r):
    m = pixel_mat('p_' + kind, image('t_' + kind, _plant_tex(kind)), rough=.8, spec=.1, alpha=True)
    s = .9 if kind == 'tallgrass' else .7; a = r.uniform(0, math.pi)
    verts, faces, uvs = [], [], []
    for k in range(2):
        c, sn = math.cos(a + k * math.pi / 2) * s / 2, math.sin(a + k * math.pi / 2) * s / 2
        b = len(verts); verts += [(-c, -sn, 0), (c, sn, 0), (c, sn, s), (-c, -sn, s)]
        faces.append((b, b + 1, b + 2, b + 3)); uvs += [(0, 0), (1, 0), (1, 1), (0, 1)]
    ob = mesh_object(f'{kind}{len(bpy.data.objects)}', verts, faces, uvs, [m], [0, 0], None, (x, y, 0))
    ob.visible_shadow = kind != 'tallgrass'


def _cloud_layer(seed, z, cover, cell=4.0, N=110):
    rng = np.random.default_rng(seed)
    def noise(k):
        g = rng.random((k + 1, k + 1)); xs = np.linspace(0, k, N)
        i = np.minimum(xs.astype(int), k - 1); f = xs - i; f = f * f * (3 - 2 * f)
        a = g[i][:, i] * (1 - f)[None, :] + g[i][:, i + 1] * f[None, :]
        b = g[i + 1][:, i] * (1 - f)[None, :] + g[i + 1][:, i + 1] * f[None, :]
        return a * (1 - f)[:, None] + b * f[:, None]
    v = noise(9) * .65 + noise(26) * .35
    on = v > np.quantile(v, 1 - cover)
    x0 = -N * cell / 2; th = 1.6
    verts, faces, mats = [], [], []
    for j in range(N):
        for i in range(N):
            if not on[j, i]: continue
            q = _face_quads(x0 + i * cell, x0 + j * cell, z, x0 + (i + 1) * cell, x0 + (j + 1) * cell, z + th)
            nb = {'front': (j - 1, i), 'back': (j + 1, i), 'left': (j, i - 1), 'right': (j, i + 1)}
            for f in FACES:
                if f in nb:
                    a, b = nb[f]
                    if 0 <= a < N and 0 <= b < N and on[a, b]: continue
                bb = len(verts); verts += q[f]; faces.append((bb, bb + 1, bb + 2, bb + 3))
                mats.append(0 if f == 'top' else 1 if f == 'bottom' else 2)
    ob = mesh_object('clouds', verts, faces, [(0, 0)] * len(verts),
                     [flat_mat('cl_top', '#ffffff', rough=1, spec=0, emit=1.3), flat_mat('cl_bot', '#c9d6e6', rough=1, spec=0, emit=.9),
                      flat_mat('cl_side', '#e8eef6', rough=1, spec=0, emit=1.1)], mats)
    ob.visible_shadow = False; ob.visible_diffuse = False; ob.visible_glossy = False
    return ob


def _torch(x, y, z, face='S'):
    """a wall torch: a stick leaning out of the wall face with a bright flame and a warm point light"""
    d = {'S': (0, -1), 'N': (0, 1), 'W': (-1, 0), 'E': (1, 0)}[face]
    px, py = x + .5 + d[0] * .55, y + .5 + d[1] * .55
    e = empty(f'torch{len(bpy.data.objects)}', None, (px, py, z + .35))
    st = box(e.name + 's', (.1, .1, .55), '#6b4a2a', e, (0, 0, 0), rough=.8); st.rotation_euler = (math.radians(-22 * d[1]), math.radians(22 * d[0]), 0)
    box(e.name + 'f', (.13, .13, .14), '#ffcf5a', e, (d[0] * .1, d[1] * .1, .3), emit=14)
    box(e.name + 'f2', (.07, .07, .08), '#fff2b8', e, (d[0] * .1, d[1] * .1, .39), emit=20)
    bpy.ops.object.light_add(type='POINT', location=(px + d[0] * .15, py + d[1] * .15, z + .75)); L = bpy.context.object
    L.data.energy = 30; L.data.color = (1, .62, .28); L.data.shadow_soft_size = .1


def _lantern(x, y, z):
    e = empty(f'lantern{len(bpy.data.objects)}', None, (x + .5, y + .5, z))
    box(e.name + 'c', (.42, .42, .5), '#2b2b2e', e, (0, 0, .25), rough=.5)
    box(e.name + 'g', (.34, .44, .34), '#ffb547', e, (0, 0, .26), emit=6)
    box(e.name + 'g2', (.44, .34, .34), '#ffb547', e, (0, 0, .26), emit=6)
    bpy.ops.object.light_add(type='POINT', location=(x + .5, y + .5, z + .3)); L = bpy.context.object
    L.data.energy = 25; L.data.color = (1, .7, .35); L.data.shadow_soft_size = .2


def _awning(x0, y0, w, cols):
    """sloped striped cloth over the stall (thin boxes, wool textures)"""
    n = w * 2
    for i in range(n):
        m = block_mat(cols[i % 2])
        verts, faces, uvs = [], [], []
        xa, xb = x0 + i * .5, x0 + (i + 1) * .5
        ya, yb, za, zb = y0 - .55, y0 + 3.2, 2.95, 3.65
        q = [(xa, ya, za), (xb, ya, za), (xb, yb, zb), (xa, yb, zb)]
        verts += q; faces.append((0, 1, 2, 3)); uvs += [(0, 0), (.5, 0), (.5, 2), (0, 2)]
        verts += [(xa, ya, za), (xb, ya, za), (xb, ya, za - .32), (xa, ya, za - .32)]   # front valance
        faces.append((4, 7, 6, 5)); uvs += [(0, 0), (.5, 0), (.5, .3), (0, .3)]
        o = mesh_object(f'awning{i}', verts, faces, uvs, [m], [0, 0])
        mod = o.modifiers.new('s', 'SOLIDIFY'); mod.thickness = .06


def _fence(cells, z=0):
    col, dark = '#a4773f', '#8a6232'
    for i, (x, y) in enumerate(cells):
        box(f'fpost{x}_{y}', (.25, .25, 1.0), dark, None, (x + .5, y + .5, z + .5), rough=.85)
        if i + 1 < len(cells):
            nx, ny = cells[i + 1]; L = math.hypot(nx - x, ny - y)
            for h in (.38, .78):
                r = box(f'frail{x}_{y}_{h}', (L, .1, .14), col, None, ((x + nx) / 2 + .5, (y + ny) / 2 + .5, z + h), rough=.85)
                r.rotation_euler.z = math.atan2(ny - y, nx - x)


def _door(x, y, side):
    """a plank door in the gap (closed)"""
    def pt(f, w, h):
        t = noise_tile('#9c7342', w, h, .06, 'door' + f); t[:, [0, -1]] *= .7; t[[0, h // 2, -1]] *= .75; return t
    loc = (x + .5, y + .5, 0)
    d = cuboid(f'door{x}{y}', (14, 3, 32), PXM, pt, None, loc)
    if side in ('W', 'E'): d.rotation_euler = (0, 0, math.pi / 2)


# ================================================================ scene, light, look
def build_world(world, stage=3):
    """the village from a world.json dict. stage 1 = ground and paths, 2 = + houses, trees, props, 3 = + sun"""
    W = World(world.get('seed', 3)); W.ground(world.get('ground', 40), world.get('hills', True))
    for p in world.get('paths', []): W.path(*p)
    if stage >= 2:
        for h in world.get('houses', []):
            W.house(h['at'][0], h['at'][1], h.get('w', 5), h.get('d', 5), h.get('h', 3), h.get('door', 'S'),
                    h.get('roof', 'dark_planks'), h.get('wall', 'planks'))
        for t in world.get('trees', []): W.tree(*t)
        if 'stall' in world:
            st = world['stall']; W.stall(st['at'][0], st['at'][1], st.get('w', 4), tuple(st.get('awning', ('wool_red', 'wool_white'))))
        for f in world.get('fences', []): W.fence(*f)
        for l in world.get('lanterns', []): W.lantern(*l)
        for tc in world.get('torches', []): W.deco.append(('torch', *tc))
        for pl in world.get('plants', []): W.deco.append((pl[2] if len(pl) > 2 else 'poppy', pl[0], pl[1]))
        for x, y, z in world.get('hay', []): W.put(x, y, z, 'hay')
        for b in world.get('blocks', []): W.put(int(b[0]), int(b[1]), int(b[2]), b[3])
        sc = world.get('scatter', {}); clear = sc.get('clear', [])
        W.scatter(sc.get('grass', 500), sc.get('flowers', 100), avoid=lambda x, y: any(a <= x <= c and b <= y <= d for a, b, c, d in clear))
        W.clouds(world.get('clouds', 16))
    W.build()
    if stage >= 3:
        sn = world.get('sun', {}); sun(sn.get('az', -60), sn.get('el', 48), sn.get('energy', 4.0), sn.get('angle', 3.0), fill=sn.get('fill', 1.1))
        if 'grade' in world: grade(world['grade'])
    return W


def scene(S, w=1080, h=1920, samples=16):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    s = bpy.context.scene
    s.render.engine = 'BLENDER_EEVEE'
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.render.fps = S.fps; s.frame_start, s.frame_end = 1, S.nf
    e = s.eevee
    for a, v in (('taa_render_samples', samples), ('use_shadows', True), ('use_raytracing', True),
                 ('shadow_ray_count', 2), ('shadow_step_count', 8), ('use_fast_gi', True), ('fast_gi_distance', 1.2),
                 ('fast_gi_method', 'GLOBAL_ILLUMINATION'), ('horizon_quality', 0.5), ('use_shadow_jitter_viewport', False),
                 ('bokeh_max_size', 220)):
        if hasattr(e, a):
            try: setattr(e, a, v)
            except Exception: pass
    try:
        ro = e.ray_tracing_options; ro.resolution_scale = '2'; ro.screen_trace_quality = .5; ro.use_denoise = True
        e.ray_tracing_method = 'SCREEN'
    except Exception: pass
    # motion blur: the shutter opens on the frame (START) and the camera is baked as steps, so a cut never smears
    s.render.use_motion_blur = True; s.render.motion_blur_shutter = 0.25
    try: s.render.motion_blur_position = 'START'
    except Exception: pass
    vs = s.view_settings
    try: vs.view_transform = 'AgX'
    except Exception: pass
    for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try: vs.look = look; break
        except Exception: pass
    vs.exposure = 0.0
    _world(s)
    _post(s)
    return s


def _world(s, top='#2a6fd6', hor='#a8d4ff', strength=0.55, amb='#dfe6ee'):
    w = bpy.data.worlds.new('cc-sky'); s.world = w
    nt = w.node_tree if w.node_tree else (setattr(w, 'use_nodes', True) or w.node_tree)
    N, L = nt.nodes, nt.links
    for n in list(N): N.remove(n)
    out = N.new('ShaderNodeOutputWorld'); bg = N.new('ShaderNodeBackground'); L.new(bg.outputs[0], out.inputs[0])
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = N.new('ShaderNodeValToRGB'); L.new(sep.outputs[2], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (*_lin(hexc(hor)), 1)
    ramp.color_ramp.elements[1].position = 0.55; ramp.color_ramp.elements[1].color = (*_lin(hexc(top)), 1)
    # the camera sees the blue gradient; the lighting sees a warm, brighter sky (bright, warm shadows like the genre)
    lp = N.new('ShaderNodeLightPath'); mix = N.new('ShaderNodeMixRGB'); mix.inputs[1].default_value = (*_lin(hexc(amb)), 1)
    L.new(lp.outputs['Is Camera Ray'], mix.inputs[0]); L.new(ramp.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = strength


def _post(s, sat=0.98):
    try:
        ng = bpy.data.node_groups.new('cc-post', 'CompositorNodeTree'); s.compositing_node_group = ng
        N, L = ng.nodes, ng.links
        rl = N.new('CompositorNodeRLayers'); out = N.new('NodeGroupOutput')
        ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        img = rl.outputs['Image']
        gl = N.new('CompositorNodeGlare')
        for a, v in (('glare_type', 'BLOOM'), ('quality', 'MEDIUM')):
            try: setattr(gl, a, v)
            except Exception: pass
        for nm, v in (('Strength', 0.25), ('Threshold', 0.9), ('Size', 0.6)):
            if nm in gl.inputs:
                try: gl.inputs[nm].default_value = v
                except Exception: pass
        L.new(img, gl.inputs[0]); img = gl.outputs[0]
        hs = N.new('CompositorNodeHueSat'); hs.name = 'cc-grade'
        if 'Saturation' in hs.inputs: hs.inputs['Saturation'].default_value = sat
        L.new(img, hs.inputs['Image'] if 'Image' in hs.inputs else hs.inputs[0]); img = hs.outputs[0]
        L.new(img, out.inputs[0])
    except Exception as ex:
        print('post skipped:', ex)


def grade(saturation=1.12, exposure=None):
    s = bpy.context.scene; ng = getattr(s, 'compositing_node_group', None)
    n = ng.nodes.get('cc-grade') if ng else None
    if n and 'Saturation' in n.inputs: n.inputs['Saturation'].default_value = saturation
    if exposure is not None: s.view_settings.exposure = exposure


def sun(az=-60, el=48, energy=7.0, angle=2.0, col=(1.0, 0.90, 0.74), fill=0.45):
    """the warm key sun: az = compass degrees the light comes FROM (0 = from -Y, 90 = from +X), el = height.
    fill = a soft second sun from the opposite side, no shadows, so faces turned away from the key still read."""
    def one(name, az, el, energy, col, shadow):
        bpy.ops.object.light_add(type='SUN'); k = bpy.context.object; k.name = name
        k.data.energy = energy * SUN_GAIN; k.data.angle = math.radians(angle); k.data.color = col
        if not shadow:
            k.data.use_shadow = False
        d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
        k.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        return k
    k = one('sun', az, el, energy, col, True)
    if fill: one('fill', az + 180, 30, fill, (1.0, 0.95, 0.88), False)
    return k


SUN_GAIN = 1.0     # world.json sun energies were written for the old softer look; build_world scales them


# ================================================================ camera: shots that cut on words
KINDS = {   # distance (in head heights of the subject), lens mm, aim drop (head heights), f-stop, height offset
    # framed like the genre: an ecu is a whole face, a cu is head and collar, an mcu head and chest, long lenses
    'ecu': (4.0, 60, 0.12, 2.4, 0.03), 'cu': (5.6, 60, 0.4, 2.2, 0.08), 'mcu': (6.8, 55, 0.7, 2.0, 0.15),
    'ms': (9.3, 50, 1.2, 2.2, 0.25), 'wide': (15.0, 35, 1.6, 3.5, 1.1), 'low': (4.2, 35, 0.2, 2.2, -1.5),
    'high': (5.3, 45, 0.6, 2.2, 2.4),
}


class Camera:
    """shots = list of dicts: at (cue), kind (ecu cu mcu ms wide low high ots two), who (subject), over (for ots),
    and (the second person for two), ang (degrees around the subject, 0 = in front), push (0.08 = 8% closer by the
    end), orbit (degrees over the shot), shake (0..1 handheld), focus (who to focus on), lens, dist, up, fstop"""

    def __init__(self, S, shots, name='cam'):
        self.S = S
        cd = bpy.data.cameras.new(name); cam = bpy.data.objects.new(name, cd); bpy.context.scene.collection.objects.link(cam)
        bpy.context.scene.camera = cam; self.cam = cam
        cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 36; cd.clip_start = 0.05; cd.clip_end = 600
        cd.dof.use_dof = True
        self.shots = sorted([dict(s, t0=S.t(s['at'])) for s in shots], key=lambda s: s['t0'])
        self.shots[0]['t0'] = 0.0

    def _shot_at(self, t):
        cur = self.shots[0]
        for s in self.shots:
            if s['t0'] <= t + 1e-6: cur = s
        i = self.shots.index(cur); t1 = self.shots[i + 1]['t0'] if i + 1 < len(self.shots) else self.S.end
        return cur, (t - cur['t0']) / max(t1 - cur['t0'], 1e-3), i

    def frame(self, t):
        s, u, i = self._shot_at(t)
        who = CHARS[s['who']]; kind = s.get('kind', 'cu')
        H = 10 * who.hs                     # head height, metres
        r = random.Random(i * 31 + 7)
        ph = [r.uniform(0, 6.28) for _ in range(6)]
        if kind == 'ots':
            over = CHARS[s['over']]; tgt = who.world_head(t) + Vector((0, 0, -0.1 * H))
            ho = over.world_head(t); fwd = (tgt - ho); fwd.z = 0; fwd.normalize()
            side = Vector((fwd.y, -fwd.x, 0)) * s.get('side', 1)
            pos = ho - fwd * (0.9 + s.get('back', 0)) + side * 0.6 * max(over.hs / PXM, .8) + Vector((0, 0, 0.12 + s.get('up', 0)))
            lens, fstop = s.get('lens', 45), s.get('fstop', 2.4)
            pos = pos + (tgt - pos) * s.get('push', .06) * u
        elif kind == 'two':
            a, b = who.world_head(t), CHARS[s['and']].world_head(t); mid = (a + b) / 2
            sep = (a - b); sep.z = 0; L = max(sep.length, .6)
            perp = Vector((-sep.y, sep.x, 0)).normalized()
            if perp.dot(Vector((math.sin(math.radians(s.get('ang', 0))), -math.cos(math.radians(s.get('ang', 0))), 0))) < 0: perp = -perp
            if 'yaw' in s: perp = Matrix.Rotation(math.radians(s['yaw']), 3, 'Z') @ perp
            lens0 = s.get('lens', 40)
            need = (L * abs(perp.cross(sep.normalized()).z) + 0.8) / (20.25 / lens0) * 1.05   # both fit the 9:16 width
            d = max(s.get('dist', 0), need) * (1 - s.get('push', .06) * u)
            tgt = mid + Vector((0, 0, -s.get('drop', .25)))
            pos = mid + perp * d + Vector((0, 0, s.get('up', 0.05)))
            lens, fstop = s.get('lens', 40), s.get('fstop', 2.8)
        else:
            dist, lens, drop, fstop, up = KINDS[kind]
            lens = s.get('lens', lens); fstop = s.get('fstop', fstop)
            head = who.world_head(t); f = who.forward(s['t0'])
            ang = math.radians(s.get('ang', 0) + s.get('orbit', 0) * u)
            dirv = Matrix.Rotation(ang, 3, 'Z') @ f
            d = s.get('dist', dist * H) * (1 - s.get('push', .07) * u)
            tgt = head + Vector((0, 0, -s.get('drop', drop) * H))
            pos = tgt + dirv * d + Vector((0, 0, s.get('up', up * H)))
            if kind == 'low': pos.z = max(pos.z, 0.25)
        # keep the lens out of blocks: slide toward the subject until it is in air. One correction per shot (the
        # biggest one any frame of the shot needs), so the camera never pops up and down inside a shot
        raw = pos.copy()
        for k in range(60):
            if not inside(pos): break
            pos = pos + (Vector((0, 0, 0.04)) if k < 20 else (tgt - pos) * 0.06)   # rise first, then slide in
        # keep the face in view: if blocks or another person stand between the lens and the subject's face, step in
        # toward the face until it is clear (never closer than 0.3 m). Such a shot also gets a wider lens in the same
        # ratio below, so the framing stays the same, as if the camera operator stepped past the person in the way.
        face = CHARS[s.get('focus', s['who'])].world_face(t)
        skip = {s['who'], s.get('focus'), s.get('over'), s.get('and')}
        occ = getattr(self, '_occ', None)
        if occ is None: self._last_blk = self._blocked(pos, face, t, skip)     # pass 1: only count blocked frames
        else:              # step in on every blocked frame; a shot blocked a quarter of the time also gets a wider lens
            d0 = (face - pos).length
            for k in range(60):
                if (face - pos).length < .3 or not self._blocked(pos, face, t, skip): break
                pos = pos + (face - pos) * 0.05
            self._last_ratio = (face - pos).length / max(d0, 1e-3)
        fix =self._fix.get(i) if hasattr(self, '_fix') else None
        if fix is not None and not inside(raw + fix): pos = raw + fix
        self._last_fix = pos - raw
        if i in getattr(self, '_ratio', {}): lens = max(18, lens * self._ratio[i])   # one lens for the whole shot
        # handheld: slow sines, scaled by distance
        sh = s.get('shake', .5) * 0.006 * (pos - tgt).length
        n = Vector((math.sin(t * 1.3 + ph[0]) + .5 * math.sin(t * 2.9 + ph[1]), math.sin(t * 1.1 + ph[2]) + .5 * math.sin(t * 3.3 + ph[3]),
                    math.sin(t * 1.7 + ph[4]) + .4 * math.sin(t * 2.3 + ph[5]))) * sh
        pos = pos + n
        for b in FX:                         # impact shakes
            if b[0] == 'shake' and 0 <= t - b[1] < b[2]:
                k = (1 - (t - b[1]) / b[2]) * b[3] * (pos - tgt).length * .02
                pos = pos + Vector((math.sin(t * 61), math.cos(t * 53), math.sin(t * 47))) * k
        foc = CHARS[s.get('focus', s['who'])].world_face(t)     # the face, not the middle of the head
        return pos, tgt, lens, fstop, (foc - pos).length, i

    SEE_THROUGH = ('bit', 'item.', 'cloud', 'tallgrass', 'poppy', 'dandelion', 'awning')

    def _blocked(self, a, b, t, skip):
        """True if the line a -> b (lens -> face) hits real geometry: a block, a wall, another person's robe or arms.
        Ray cast against the scene at the frame bake() has set; plants, bits, items and clouds do not count."""
        v = b - a; L = v.length
        if L < .4 or not hasattr(self, '_dg'): return False
        scn = bpy.context.scene
        hit, loc, nrm, idx, ob, mat = scn.ray_cast(self._dg, a, v / L, distance=L - .15)
        if not hit: return False
        nm = ob.name
        return not nm.startswith(self.SEE_THROUGH) and not any(k and (nm == k or nm.startswith(k + '.')) for k in skip)

    def bake(self):
        T = self.S.times(); P, Q, Ls, Fs, Ds = [], [], [], [], []
        for a in ('_fix', '_occ', '_ratio'): self.__dict__.pop(a, None)
        scn = bpy.context.scene; fps = self.S.fps

        def at(t):                                    # the characters are baked: put the scene on this frame
            scn.frame_set(int(round(t * fps)) + 1); self._dg = bpy.context.evaluated_depsgraph_get()
        cnt = {}
        for t in T:                                   # pass 1: how often each shot's face is blocked
            at(t); i = self.frame(t)[5]; c = cnt.setdefault(i, [0, 0]); c[0] += self._last_blk; c[1] += 1
        self._occ = {i for i, (b, n) in cnt.items() if b >= .25 * n}
        fix, ratio = {}, {}
        for t in T:                                   # pass 2: the largest lens correction each shot needs
            self._last_ratio = 1.0
            at(t); i = self.frame(t)[5]; d = self._last_fix
            if i not in fix or d.length > fix[i].length: fix[i] = d.copy()
            if i in self._occ: ratio[i] = min(ratio.get(i, 1.0), self._last_ratio)
        self._fix, self._ratio = fix, ratio
        prev = None
        for t in T:
            at(t); pos, tgt, lens, fstop, fd, i = self.frame(t)
            q = (tgt - pos).to_track_quat('-Z', 'Y')
            if prev is not None and q.dot(prev) < 0: q = -q
            prev = q; P.append(pos); Q.append(q); Ls.append(lens); Fs.append(fstop); Ds.append(fd)
        c = self.cam; c.rotation_mode = 'QUATERNION'
        # steps, not slopes: with the shutter opening on the frame, motion blur never smears across a cut
        for k in range(3): bake(c, 'location', [p[k] for p in P], k, constant=True)
        for k in range(4): bake(c, 'rotation_quaternion', [q[k] for q in Q], k, constant=True)
        bake(c.data, 'lens', Ls, constant=True); bake(c.data, 'dof.aperture_fstop', Fs, constant=True)
        bake(c.data, 'dof.focus_distance', Ds, constant=True)

    def cuts(self):
        return [round(s['t0'], 3) for s in self.shots]


# ================================================================ effects
def burst(S, t, pos, n=10, cols=('#8a5f3c', '#5fae36', '#6b4527'), size=.09, speed=2.4, life=0.9, seed=1):
    """little blocks that pop out and fall (dirt, sparks): at time t from pos"""
    t0 = S.t(t); r = random.Random(seed); T = S.times()
    for i in range(n):
        v = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(1.2, 2.2))).normalized() * speed * r.uniform(.6, 1.2)
        ob = box(f'bit{seed}_{i}', (size,) * 3, r.choice(cols), None, pos, rough=.9)
        dt = np.clip(T - t0, 0, None)
        x = pos[0] + v.x * dt; y = pos[1] + v.y * dt; z = np.maximum(pos[2] + v.z * dt - 4.9 * dt ** 2, size / 2)
        bake(ob, 'location', x, 0); bake(ob, 'location', y, 1); bake(ob, 'location', z, 2)
        bake(ob, 'hide_render', (T < t0) | (T > t0 + life), constant=True)
        bake(ob, 'rotation_euler', dt * r.uniform(4, 9), 0)


def shake(S, t, dur=0.25, amp=1.0):
    FX.append(('shake', S.t(t), dur, amp))


def bake_all(S, cam=None):
    for c in CHARS.values(): c.bake()
    if cam: cam.bake()


def save(path='scene.blend'):
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path), compress=True)
    print('saved', path)


def clear_lens(cam, radius=1.1):
    """remove plants that would sit right in front of the lens in any frame (tall grass filling the frame)"""
    pts = []
    fc = [f for f in _fcurves(cam.animation_data.action) if f.data_path == 'location']
    n = len(fc[0].keyframe_points)
    for i in range(0, n, 3):
        pts.append(Vector([fc[k].keyframe_points[i].co[1] for k in range(3)]))
    gone = 0
    for o in list(bpy.data.objects):
        if o.name.startswith(('tallgrass', 'poppy', 'dandelion')):
            for p in pts:
                if p.z < 2.2 and (Vector((o.location.x + 0, o.location.y, 0)) - Vector((p.x, p.y, 0))).length < radius:
                    bpy.data.objects.remove(o); gone += 1; break
    print('plants cleared from the lens:', gone)
