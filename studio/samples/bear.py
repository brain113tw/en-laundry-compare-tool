"""A teddy bear, dirty and clean, photographed from two slightly different hand-held positions.

usage: bear.py <before|after> <out.png> [scale] [samples]
Everything is generated from numbers here: no third-party models, textures or photos.
"""
import math, sys, time
import numpy as np
import bpy
from mathutils import Matrix, Vector

state, out = sys.argv[1], sys.argv[2]
scale = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
samples = int(sys.argv[4]) if len(sys.argv) > 4 else 128
dirty = state == 'before'
rng = np.random.default_rng(11)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = scene.collection


def material(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links


def bsdf_of(nodes): return next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')


def simple(name, color, rough=.6, **kw):
    m, n, l = material(name); b = bsdf_of(n)
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough
    for k, v in kw.items(): b.inputs[k.replace('_', ' ')].default_value = v
    return m


# ------------------------------------------------------------------ value noise in numpy, for dirt and curls
def noise3(p, freq, seed):
    r = np.random.default_rng(seed); table = r.random(4096).astype(np.float32)
    q = p * freq + 1000.0; i = np.floor(q).astype(np.int64); f = q - i; f = f * f * (3 - 2 * f)
    def h(dx, dy, dz): return table[((i[:, 0] + dx) * 73856093 ^ (i[:, 1] + dy) * 19349663 ^ (i[:, 2] + dz) * 83492791) & 4095]
    x, y, z = f[:, 0], f[:, 1], f[:, 2]
    return ((h(0, 0, 0) * (1 - x) + h(1, 0, 0) * x) * (1 - y) + (h(0, 1, 0) * (1 - x) + h(1, 1, 0) * x) * y) * (1 - z) + \
           ((h(0, 0, 1) * (1 - x) + h(1, 0, 1) * x) * (1 - y) + (h(0, 1, 1) * (1 - x) + h(1, 1, 1) * x) * y) * z


def fbm(p, freq, seed, octaves=4):
    v = 0; a = .5; t = 0
    for o in range(octaves): v = v + a * noise3(p, freq * 2 ** o, seed + o); t += a; a *= .5
    return v / t


def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ body parts: ellipsoids (centre, radii, rotation)
def rot(x=0, y=0, z=0): return np.array(Matrix.Rotation(math.radians(z), 3, 'Z') @ Matrix.Rotation(math.radians(y), 3, 'Y') @ Matrix.Rotation(math.radians(x), 3, 'X'))


parts = [
    ('body', (0, .02, .60), (.50, .44, .57), rot()),
    ('head', (0, -.04, 1.43), (.445, .40, .395), rot(x=4)),
    ('muzzle', (0, -.375, 1.335), (.205, .15, .150), rot()),
    ('ear_l', (-.335, .02, 1.755), (.165, .075, .165), rot(y=-18)),
    ('ear_r', (.335, .02, 1.755), (.165, .075, .165), rot(y=18)),
    ('arm_l', (-.560, -.15, .80), (.150, .165, .345), rot(x=-24, y=30)),
    ('arm_r', (.560, -.15, .80), (.150, .165, .345), rot(x=-24, y=-30)),
    ('leg_l', (-.375, -.50, .215), (.205, .40, .205), rot(z=16)),
    ('leg_r', (.375, -.50, .215), (.205, .40, .205), rot(z=-16)),
]
sole = {'leg_l': rot(z=16), 'leg_r': rot(z=-16)}


def add_ellipsoid(name, c, r, R, mat, seg=48):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1)
    o = bpy.context.object; o.name = name
    o.matrix_world = Matrix.Translation(c) @ Matrix(R.tolist()).to_4x4() @ Matrix.Diagonal((*r, 1))
    bpy.ops.object.shade_smooth(); o.data.materials.append(mat)
    return o


# ------------------------------------------------------------------ dirt: how dirty each point of the bear is, and with what
cream = np.array([.940, .690, .385]); light = np.array([.985, .850, .600])
grime = np.array([.270, .215, .150]); mud = np.array([.080, .044, .020])
blobs = [((.14, -.44, .74), .30, 1.0), ((-.20, -.36, .43), .24, .85), ((-.07, -.52, 1.28), .15, .75), ((-.63, -.33, .58), .19, 1.0), ((.36, -.85, .23), .17, .9),
         ((.27, -.33, 1.60), .15, .7), ((-.36, .0, 1.86), .13, .85), ((.52, -.27, .98), .13, .65), ((-.42, -.55, .34), .15, .75)]


def colour_at(p, part):
    base = cream + (light - cream) * fbm(p, 3.1, 5)[:, None]
    if part == 'muzzle': base = base * .35 + light * .65
    if not dirty: return np.clip(base * (0.97 + .08 * rng.random((len(p), 1))), 0, 1)
    g = np.clip(.42 + .62 * (fbm(p, 2.4, 21) - .38), 0, 1)
    g = np.clip(g + .30 * smooth(.62, .05, p[:, 2]), 0, .92)                       # the lower it sits, the greyer it gets
    c = base * (1 - g[:, None]) + (grime * (.75 + .5 * fbm(p, 7, 31))[:, None]) * g[:, None]
    warp = (np.stack([fbm(p, 4.5, 41 + k) for k in range(3)], 1) - .5) * .30
    for (b, r, s) in blobs:
        dist = np.linalg.norm(p + warp - np.array(b), axis=1)
        a = s * smooth(r * 1.12, r * .42, dist) * (.72 + .5 * fbm(p, 11, 51)); a = np.clip(a, 0, .96)
        c = c * (1 - a[:, None]) + (mud * (.7 + .9 * fbm(p, 16, 61))[:, None]) * a[:, None]
    return np.clip(c * (0.9 + .2 * rng.random((len(p), 1))), 0, 1)


# ------------------------------------------------------------------ fur as real strands
def inside_any(p, skip):
    hit = np.zeros(len(p), bool)
    for name, c, r, R in parts:
        if name == skip: continue
        q = (p - np.array(c)) @ R / (np.array(r) * .985)
        hit |= (q ** 2).sum(1) < 1
    return hit


roots, normals, colours, lengths = [], [], [], []
DENSITY = 34000 if scale > .5 else 16000
for name, c, r, R in parts:
    r_ = np.array(r); area = 4 * math.pi * (((r_[0] * r_[1]) ** 1.6 + (r_[0] * r_[2]) ** 1.6 + (r_[1] * r_[2]) ** 1.6) / 3) ** (1 / 1.6)
    n = int(area * DENSITY); v = rng.normal(size=(n * 2, 3)); v /= np.linalg.norm(v, axis=1)[:, None]
    stretch = np.linalg.norm(v / r_, axis=1) * r_.prod(); keep = rng.random(len(v)) < stretch / stretch.max(); v = v[keep][:n]
    p = (v * r_) @ R.T + np.array(c); nn = (v / r_); nn /= np.linalg.norm(nn, axis=1)[:, None]; nn = nn @ R.T
    ok = ~inside_any(p, name) & (p[:, 2] > .012)
    local_y = v[:, 1]
    if name in sole: ok &= local_y > -.86                                            # the soles are suede, not fur
    p, nn = p[ok], nn[ok]
    ln = np.full(len(p), {'muzzle': .036, 'ear_l': .046, 'ear_r': .046}.get(name, .062))
    if name == 'head':                                                               # keep the fur short around the eyes
        for sx in (-1, 1): ln *= .38 + .62 * smooth(.055, .13, np.linalg.norm(p - np.array([sx * .158, -.400, 1.475]), axis=1))
    roots.append(p); normals.append(nn); colours.append(colour_at(p, name)); lengths.append(ln)
P, N, C, L = map(np.concatenate, (roots, normals, colours, lengths))
print('strands', len(P), flush=True)

STEPS = 7
u = np.linspace(0, 1, STEPS)
t1 = np.cross(N, [0.0, 0.0, 1.0]); t1 /= np.linalg.norm(t1, axis=1)[:, None] + 1e-9; t2 = np.cross(N, t1)
lean = np.stack([fbm(P, 5.0, 71 + k, 2) - .5 for k in range(3)], 1) * (1.5 if dirty else 1.15) + rng.normal(size=P.shape) * (.10 if dirty else .17)
gravity = np.array([0, 0, -1.0]) * (.62 if dirty else .20)
L = L * (.62 + .38 * rng.random(len(L))) * (.80 if dirty else 1.0)
phase = fbm(P, 9.0, 81, 2) * 26 + rng.random(len(P)) * (1.0 if dirty else 2.4); curl = .0085 * (.75 if dirty else 1.0)
if dirty:                                                                            # matted: tips gather into clumps
    k = 5200; centres = P[rng.choice(len(P), k, replace=False)]
    from mathutils.kdtree import KDTree
    tree = KDTree(k); [tree.insert(q, i) for i, q in enumerate(centres)]; tree.balance()
    owner = np.array([tree.find(q)[1] for q in P]); target = centres[owner]
pts = np.zeros((len(P), STEPS, 3), np.float32)
for s, uu in enumerate(u):
    d = N * uu + (lean + gravity) * uu * uu * .75
    q = P + d * L[:, None] + (t1 * np.cos(phase + uu * 9.5)[:, None] + t2 * np.sin(phase + uu * 9.5)[:, None]) * curl * uu
    if dirty: q = q + (target + d * L[:, None] * .92 - q) * (.72 * uu ** 1.4)
    pts[:, s] = q
fur = bpy.data.hair_curves.new('fur'); fur.add_curves([STEPS] * len(P))
fur.attributes['position'].data.foreach_set('vector', pts.reshape(-1))
rad = np.repeat((.00235 * (1.0 - .72 * u))[None], len(P), 0).astype(np.float32)
(fur.attributes.get('radius') or fur.attributes.new('radius', 'FLOAT', 'POINT')).data.foreach_set('value', rad.reshape(-1))
fur.attributes.new('tint', 'FLOAT_COLOR', 'CURVE').data.foreach_set('color', np.concatenate([C, np.ones((len(C), 1))], 1).astype(np.float32).reshape(-1))
fur_obj = bpy.data.objects.new('fur', fur); col.objects.link(fur_obj)
m, n, l = material('fur'); b = bsdf_of(n); a = n.new('ShaderNodeAttribute'); a.attribute_name = 'tint'
info = n.new('ShaderNodeHairInfo'); ramp = n.new('ShaderNodeMapRange'); ramp.inputs['To Min'].default_value = .62; ramp.inputs['To Max'].default_value = 1.06
mix = n.new('ShaderNodeVectorMath'); mix.operation = 'SCALE'
l.new(info.outputs['Intercept'], ramp.inputs['Value']); l.new(a.outputs['Color'], mix.inputs[0]); l.new(ramp.outputs['Result'], mix.inputs['Scale'])
l.new(mix.outputs['Vector'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .85 if dirty else .62
b.inputs['Sheen Weight'].default_value = 0 if dirty else .25
fur.materials.append(m)

skin = simple('skin', tuple(cream * (.32 if dirty else .72)), .9)
for name, c, r, R in parts: add_ellipsoid(name, c, tuple(np.array(r) * .995), R, skin)

# ------------------------------------------------------------------ soles, eyes, nose, mouth, bow
def shade(clean, dirt, amount): return tuple(np.array(clean) * (1 - amount) + np.array(dirt) * amount) if dirty else clean


m, n, l = material('suede'); b = bsdf_of(n)
tc = n.new('ShaderNodeTexCoord'); ns = n.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 3.2; ns.inputs['Detail'].default_value = 8; ns.inputs['Roughness'].default_value = .65
rp = n.new('ShaderNodeValToRGB'); l.new(tc.outputs['Object'], ns.inputs['Vector']); l.new(ns.outputs['Fac'], rp.inputs['Fac'])
rp.color_ramp.elements[0].position = .36; rp.color_ramp.elements[1].position = .66
rp.color_ramp.elements[0].color = (.045, .028, .016, 1) if dirty else (.52, .315, .175, 1); rp.color_ramp.elements[1].color = (.24, .165, .105, 1) if dirty else (.60, .375, .215, 1)
l.new(rp.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .95; b.inputs['Sheen Weight'].default_value = .4
fine = n.new('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 55; bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .25
l.new(tc.outputs['Object'], fine.inputs['Vector']); l.new(fine.outputs['Fac'], bump.inputs['Height']); l.new(bump.outputs['Normal'], b.inputs['Normal'])
for key, sx in (('leg_l', -1), ('leg_r', 1)):
    name, c, r, R = next(p for p in parts if p[0] == key)
    centre = np.array(c) + R @ np.array([0, -r[1] * .905, 0]); add_ellipsoid('sole' + key, tuple(centre), (.118, .035, .122), R, m)
black = simple('eye', (.006, .004, .003), .035, Coat_Weight=1.0) if not dirty else simple('eye', (.022, .018, .015), .32, Coat_Weight=.25)
for sx in (-1, 1): add_ellipsoid('eye', (sx * .158, -.432, 1.478), (.050, .036, .052), rot(z=sx * 14), black)
nose = simple('nose', shade((.028, .014, .010), (.04, .03, .02), .5), .42)
add_ellipsoid('nose', (0, -.552, 1.385), (.074, .034, .046), rot(x=-10), nose)


def cord(points, r, mat):
    cu = bpy.data.curves.new('cord', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 4; cu.resolution_u = 16
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(points) - 1)
    for bp, q in zip(sp.bezier_points, points): bp.co = q; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    o = bpy.data.objects.new('cord', cu); col.objects.link(o); cu.materials.append(mat); return o


cord([(0, -.570, 1.350), (0, -.574, 1.305), (0, -.566, 1.272)], .0085, nose)
for sx in (-1, 1): cord([(0, -.566, 1.274), (sx * .045, -.558, 1.243), (sx * .098, -.528, 1.250), (sx * .128, -.498, 1.278)], .0085, nose)

m, n, l = material('ribbon'); b = bsdf_of(n); tc = n.new('ShaderNodeTexCoord')
if dirty:
    ns = n.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 4; ns.inputs['Detail'].default_value = 7; rp = n.new('ShaderNodeValToRGB')
    rp.color_ramp.elements[0].position = .38; rp.color_ramp.elements[1].position = .64; rp.color_ramp.elements[0].color = (.045, .020, .016, 1); rp.color_ramp.elements[1].color = (.19, .040, .036, 1)
    l.new(tc.outputs['Object'], ns.inputs['Vector']); l.new(ns.outputs['Fac'], rp.inputs['Fac']); l.new(rp.outputs['Color'], b.inputs['Base Color'])
else: b.inputs['Base Color'].default_value = (.56, .018, .030, 1)
b.inputs['Roughness'].default_value = .82 if dirty else .40; b.inputs['Sheen Weight'].default_value = .3
wv = n.new('ShaderNodeTexNoise'); wv.inputs['Scale'].default_value = 5.0; wv.inputs['Detail'].default_value = 2; wv.inputs['Distortion'].default_value = .8; bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .30; bump.inputs['Distance'].default_value = .05
l.new(tc.outputs['Object'], wv.inputs['Vector']); l.new(wv.outputs['Fac'], bump.inputs['Height']); l.new(bump.outputs['Normal'], b.inputs['Normal'])
ribbon = m; knot_m = m.copy(); next(k for k in knot_m.node_tree.nodes if k.type == 'BUMP').inputs['Strength'].default_value = .02


def surface(name, fn, nu, nv, mat, thick=.008):
    verts = [fn(i / (nu - 1), j / (nv - 1)) for i in range(nu) for j in range(nv)]
    faces = [(i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j) for i in range(nu - 1) for j in range(nv - 1)]
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.materials.append(mat); o = bpy.data.objects.new(name, me); col.objects.link(o)
    me.shade_smooth(); s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = thick; o.modifiers.new('b', 'SUBSURF').render_levels = 2; return o


NECK = 1.085
def loop(sx):
    def f(u, v):                                     # u round the loop, v across the ribbon
        a = u * 2 * math.pi; reach = .235; h = .118 * (.32 + .68 * math.sin(math.pi * min(1, max(0, (1 - math.cos(a)) / 2))) ** .8)
        x = .018 + reach * (1 - math.cos(a)) / 2; y = -.030 * math.sin(a) * 1.7
        return (sx * x, -.545 + y - .035 * math.sin(math.pi * x / reach) - .013 * math.sin(v * math.pi * 6) * max(0, 1 - 1.5 * x / reach), NECK + (v - .5) * 2 * h + .030 * (x / reach) + .008 * math.sin(6 * a + 5 * v))
    return f


def tail(sx):
    def f(u, v):
        w = .052 * (.45 + .75 * u); return (sx * (.022 + .125 * u + (v - .5) * 2 * w * .8), -.560 - .030 * math.sin(u * 3.2) + .010 * math.sin(v * 7), NECK - .03 - .235 * u - (v - .5) * sx * .0 + (.030 * abs(v - .5) * 2 if u > .97 else 0))
    return f


for sx in (-1, 1): surface('loop', loop(sx), 44, 30, ribbon); surface('tail', tail(sx), 18, 8, ribbon)
add_ellipsoid('knot', (0, -.575, NECK), (.046, .036, .054), rot(), knot_m)
def band(u, v): a = u * 2 * math.pi; return (.395 * math.sin(a), -.075 - .42 * math.cos(a), NECK + .012 + (v - .5) * .085 - .02 * math.cos(a))
surface('band', band, 72, 5, ribbon)

# ------------------------------------------------------------------ the room: a plank table and a painted wall
m, n, l = material('wood'); b = bsdf_of(n); tc = n.new('ShaderNodeTexCoord'); mp = n.new('ShaderNodeMapping'); l.new(tc.outputs['Object'], mp.inputs['Vector'])
sep = n.new('ShaderNodeSeparateXYZ'); l.new(mp.outputs['Vector'], sep.inputs['Vector'])
def math_node(op, a, bval=None):
    k = n.new('ShaderNodeMath'); k.operation = op
    for i, v in enumerate((a, bval)):
        if v is None: continue
        if isinstance(v, (int, float)): k.inputs[i].default_value = v
        else: l.new(v, k.inputs[i])
    return k.outputs[0]
PLANK = .34
idx = math_node('FLOOR', math_node('DIVIDE', sep.outputs['Y'], PLANK)); frac = math_node('FRACT', math_node('DIVIDE', sep.outputs['Y'], PLANK))
wn = n.new('ShaderNodeTexWhiteNoise'); wn.noise_dimensions = '1D'; l.new(idx, wn.inputs['W'])
comb = n.new('ShaderNodeCombineXYZ'); l.new(math_node('ADD', math_node('MULTIPLY', sep.outputs['X'], .42), math_node('MULTIPLY', wn.outputs['Value'], 40)), comb.inputs['X']); l.new(math_node('MULTIPLY', sep.outputs['Y'], 5.2), comb.inputs['Y']); l.new(math_node('MULTIPLY', wn.outputs['Value'], 17), comb.inputs['Z'])
gr = n.new('ShaderNodeTexNoise'); gr.inputs['Scale'].default_value = 2.1; gr.inputs['Detail'].default_value = 9; gr.inputs['Roughness'].default_value = .62; gr.inputs['Distortion'].default_value = 1.3; l.new(comb.outputs[0], gr.inputs['Vector'])
rp = n.new('ShaderNodeValToRGB'); l.new(gr.outputs['Fac'], rp.inputs['Fac']); e = rp.color_ramp.elements; e[0].position = .28; e[0].color = (.085, .040, .018, 1); e[1].position = .74; e[1].color = (.42, .245, .120, 1); k = rp.color_ramp.elements.new(.5); k.color = (.235, .122, .056, 1)
hsv = n.new('ShaderNodeHueSaturation'); l.new(rp.outputs['Color'], hsv.inputs['Color']); l.new(math_node('ADD', math_node('MULTIPLY', wn.outputs['Value'], .55), .72), hsv.inputs['Value'])
gap = math_node('MINIMUM', frac, math_node('SUBTRACT', 1, frac)); gapmask = n.new('ShaderNodeMapRange'); gapmask.inputs['From Max'].default_value = .018; l.new(gap, gapmask.inputs['Value'])
dark = n.new('ShaderNodeVectorMath'); dark.operation = 'SCALE'; l.new(hsv.outputs['Color'], dark.inputs[0]); l.new(math_node('ADD', math_node('MULTIPLY', gapmask.outputs['Result'], .92), .08), dark.inputs['Scale']); l.new(dark.outputs['Vector'], b.inputs['Base Color'])
rr = n.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = .30; rr.inputs['To Max'].default_value = .58; l.new(gr.outputs['Fac'], rr.inputs['Value']); l.new(rr.outputs['Result'], b.inputs['Roughness'])
bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .35; bump.inputs['Distance'].default_value = .012; l.new(math_node('ADD', math_node('MULTIPLY', gr.outputs['Fac'], .35), gapmask.outputs['Result']), bump.inputs['Height']); l.new(bump.outputs['Normal'], b.inputs['Normal'])
bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0)); bpy.context.object.data.materials.append(m)

m, n, l = material('wall'); b = bsdf_of(n); tc = n.new('ShaderNodeTexCoord'); ns = n.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 1.1; ns.inputs['Detail'].default_value = 10; ns.inputs['Roughness'].default_value = .7
rp = n.new('ShaderNodeValToRGB'); l.new(tc.outputs['Object'], ns.inputs['Vector']); l.new(ns.outputs['Fac'], rp.inputs['Fac']); rp.color_ramp.elements[0].position = .3; rp.color_ramp.elements[1].position = .72
rp.color_ramp.elements[0].color = (.105, .205, .205, 1); rp.color_ramp.elements[1].color = (.185, .325, .315, 1); l.new(rp.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .8
f2 = n.new('ShaderNodeTexNoise'); f2.inputs['Scale'].default_value = 26; f2.inputs['Detail'].default_value = 6; l.new(tc.outputs['Object'], f2.inputs['Vector']); bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .22; l.new(f2.outputs['Fac'], bump.inputs['Height']); l.new(bump.outputs['Normal'], b.inputs['Normal'])
bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 2.1, 3), rotation=(math.pi / 2, 0, 0)); bpy.context.object.data.materials.append(m)
white = simple('trim', (.70, .70, .66), .45)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.05, .30)); o = bpy.context.object; o.scale = (14, .10, .60); o.data.materials.append(white)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.02, .62)); o = bpy.context.object; o.scale = (14, .16, .05); o.data.materials.append(white)

# ------------------------------------------------------------------ light: one big window on the left, a little fill
def area(loc, target, size, power, color):
    d = bpy.data.lights.new('area', 'AREA'); d.shape = 'RECTANGLE'; d.size, d.size_y = size; d.energy = power; d.color = color
    o = bpy.data.objects.new('area', d); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); col.objects.link(o)


area((-3.6, -2.6, 3.3), (0, -.1, .9), (1.9, 2.6), 330, (1.0, .955, .89)); area((3.8, -2.6, 1.9), (0, 0, .9), (2.2, 2.2), 42, (.80, .90, 1.0)); area((1.7, 1.6, 3.5), (0, 0, 1.4), (1.4, .8), 95, (1.0, .97, .92))
w = bpy.data.worlds.new('w'); scene.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (.62, .74, .86, 1); bg.inputs[1].default_value = .22

# ------------------------------------------------------------------ two photographs, taken by hand on two different days
cam = bpy.data.cameras.new('cam'); cam_o = bpy.data.objects.new('cam', cam); col.objects.link(cam_o); scene.camera = cam_o
cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 24
if dirty: pos, aim, roll, cam.lens = Vector((.26, -6.05, 1.74)), Vector((.045, 0, .915)), -3.2, 47.5
else: pos, aim, roll, cam.lens = Vector((-.02, -5.95, 1.62)), Vector((0, 0, .935)), 0.0, 50.0
q = (aim - pos).to_track_quat('-Z', 'Y'); cam_o.location = pos; cam_o.rotation_euler = (q @ Matrix.Rotation(math.radians(roll), 3, 'Z').to_quaternion()).to_euler()
cam.dof.use_dof = True; cam.dof.focus_distance = 5.45; cam.dof.aperture_fstop = 2.0

scene.render.engine = 'CYCLES'; c = scene.cycles; c.device = 'CPU'; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.max_bounces = 7; c.diffuse_bounces = 4; c.transparent_max_bounces = 6
try: c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
except Exception as err: print('denoiser', err)
scene.render.resolution_x, scene.render.resolution_y = 1200, 1600; scene.render.resolution_percentage = int(100 * scale); scene.render.threads_mode = 'AUTO'
scene.view_settings.view_transform = 'AgX'
try: scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception as err: print('look', err)
scene.view_settings.exposure = .42 if not dirty else .24
scene.render.image_settings.file_format = 'PNG'; scene.render.filepath = out
t = time.time(); bpy.ops.render.render(write_still=True); print('rendered', state, '%.0f s' % (time.time() - t), flush=True)
