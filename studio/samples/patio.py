"""A stone patio, neglected and pressure-washed, photographed from two slightly different spots.

usage: patio.py <before|after> <out.png> [scale] [samples]
Everything is generated from numbers here: no third-party models, textures or photos.
"""
import math, sys, time
import numpy as np
import bpy
from mathutils import Matrix, Vector

state, out = sys.argv[1], sys.argv[2]; scale = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0; samples = int(sys.argv[4]) if len(sys.argv) > 4 else 96
dirty = state == 'before'; rng = np.random.default_rng(23)
bpy.ops.wm.read_factory_settings(use_empty=True); scene = bpy.context.scene; col = scene.collection


def material(name): m = bpy.data.materials.new(name); m.use_nodes = True; return m, m.node_tree.nodes, m.node_tree.links
def bsdf_of(nodes): return next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')


def noise2(p, freq, seed, octaves=4):
    v = 0; t = 0; a = .5
    for o in range(octaves):
        table = np.random.default_rng(seed + o).random(4096); q = p * freq * 2 ** o + 500; i = np.floor(q).astype(np.int64); f = q - i; f = f * f * (3 - 2 * f)
        h = lambda dx, dy: table[((i[:, 0] + dx) * 73856093 ^ (i[:, 1] + dy) * 19349663) & 4095]; x, y = f[:, 0], f[:, 1]
        v = v + a * ((h(0, 0) * (1 - x) + h(1, 0) * x) * (1 - y) + (h(0, 1) * (1 - x) + h(1, 1) * x) * y); t += a; a *= .5
    return v / t


def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ slabs: real boxes with worn edges, no two alike
TW, TH, GAP = .60, .40, .014; EDGE = 1.28                                               # the patio ends at x = EDGE, then lawn
m, n, l = material('stone'); b = bsdf_of(n); tc = n.new('ShaderNodeTexCoord'); oi = n.new('ShaderNodeObjectInfo'); geo = n.new('ShaderNodeNewGeometry')
def noise(vec, sc, det=8, rough=.6, dist=0):
    k = n.new('ShaderNodeTexNoise'); k.inputs['Scale'].default_value = sc; k.inputs['Detail'].default_value = det; k.inputs['Roughness'].default_value = rough; k.inputs['Distortion'].default_value = dist; l.new(vec, k.inputs['Vector']); return k.outputs['Fac']
def ramp(fac, stops):
    r = n.new('ShaderNodeValToRGB'); l.new(fac, r.inputs['Fac']); e = r.color_ramp.elements; e[0].position, e[0].color = stops[0]; e[1].position, e[1].color = stops[-1]
    for p, c in stops[1:-1]: k = e.new(p); k.color = c
    return r.outputs['Color']
def mix(a, bb, f, mode='MIX'):
    k = n.new('ShaderNodeMix'); k.data_type = 'RGBA'; k.blend_type = mode
    for sock, v in ((k.inputs[6], a), (k.inputs[7], bb)):
        if isinstance(v, tuple): sock.default_value = v
        else: l.new(v, sock)
    if isinstance(f, float): k.inputs[0].default_value = f
    else: l.new(f, k.inputs[0])
    return k.outputs[2]
g1 = lambda v: (v, v, v, 1)
tone = ramp(oi.outputs['Random'], [(0, (.62, .40, .215, 1)), (.3, (.74, .53, .31, 1)), (.55, (.56, .43, .30, 1)), (.8, (.78, .59, .355, 1)), (1, (.66, .40, .225, 1))])
vein = ramp(noise(geo.outputs['Position'], 3.2, 9, .68, 1.6), [(.28, g1(.70)), (.72, g1(1.12))]); grain = ramp(noise(geo.outputs['Position'], 95, 4, .7), [(.3, g1(.86)), (.7, g1(1.08))])
colour = mix(mix(tone, vein, 1.0, 'MULTIPLY'), grain, 1.0, 'MULTIPLY')
if dirty:
    film = ramp(noise(geo.outputs['Position'], .9, 10, .66, .6), [(.30, g1(.96)), (.62, g1(.62))]); colour = mix(colour, (.075, .080, .052, 1), film)
    black = ramp(noise(geo.outputs['Position'], 7.5, 8, .72, .4), [(.50, g1(0)), (.62, g1(.85))]); colour = mix(colour, (.018, .018, .014, 1), black)
    green = ramp(noise(geo.outputs['Position'], 2.1, 9, .7, .9), [(.48, g1(0)), (.68, g1(.80))]); colour = mix(colour, (.055, .095, .022, 1), green)
l.new(colour, b.inputs['Base Color']); b.inputs['Roughness'].default_value = .93 if dirty else .78
bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .55; bump.inputs['Distance'].default_value = .006; s1 = n.new('ShaderNodeMath'); s1.operation = 'ADD'; l.new(noise(geo.outputs['Position'], 6, 10, .65), s1.inputs[0]); l.new(noise(geo.outputs['Position'], 60, 5, .6), s1.inputs[1]); l.new(s1.outputs[0], bump.inputs['Height']); l.new(bump.outputs['Normal'], b.inputs['Normal'])
stone = m
bpy.ops.mesh.primitive_cube_add(size=1); base = bpy.context.object; base.data.materials.append(stone); mesh = base.data; bpy.data.objects.remove(base)
joints = []; row = 0; y = -1.6
while y < 6.4:
    x = -3.6 + (TW + GAP) * (.5 if row % 2 else 0) + (row % 3) * .03
    while x < EDGE - .02:
        w = min(TW, EDGE - x)
        if w > .08:
            o = bpy.data.objects.new('slab', mesh); o.scale = (w, TH, .045); o.location = (x + w / 2, y + TH / 2, -.0225 + rng.normal(0, .0016)); o.rotation_euler = (rng.normal(0, .0032), rng.normal(0, .0032), rng.normal(0, .0025)); col.objects.link(o)
            bv = o.modifiers.new('b', 'BEVEL'); bv.width = .007 / max(w, .3); bv.segments = 3; joints += [((x + w + GAP / 2, y), (x + w + GAP / 2, y + TH)), ((x, y - GAP / 2), (x + w, y - GAP / 2))]
        x += TW + GAP
    y += TH + GAP; row += 1
m, n, l = material('sand'); b = bsdf_of(n); b.inputs['Base Color'].default_value = (.045, .042, .026, 1) if dirty else (.33, .27, .19, 1); b.inputs['Roughness'].default_value = 1
bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 2, -.016)); bpy.context.object.data.materials.append(m)


# ------------------------------------------------------------------ everything that grows: strands
def strands(name, roots, length, lean, width, tint, rough=.55, steps=5):
    u = np.linspace(0, 1, steps); k = len(roots); d = np.concatenate([lean, np.ones((k, 1))], 1); pts = np.zeros((k, steps, 3), np.float32)
    for s, v in enumerate(u): pts[:, s] = roots + np.stack([d[:, 0] * v ** 1.7, d[:, 1] * v ** 1.7, v - .30 * (lean ** 2).sum(1) * v * v], 1) * length[:, None]
    c = bpy.data.hair_curves.new(name); c.add_curves([steps] * k); c.attributes['position'].data.foreach_set('vector', pts.reshape(-1)); r = (width[:, None] * (1 - .85 * u ** 1.5)[None]).astype(np.float32)
    (c.attributes.get('radius') or c.attributes.new('radius', 'FLOAT', 'POINT')).data.foreach_set('value', r.reshape(-1)); c.attributes.new('tint', 'FLOAT_COLOR', 'CURVE').data.foreach_set('color', np.concatenate([tint, np.ones((k, 1))], 1).astype(np.float32).reshape(-1))
    m, n, l = material(name); b = bsdf_of(n); a = n.new('ShaderNodeAttribute'); a.attribute_name = 'tint'; l.new(a.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = rough; c.materials.append(m); o = bpy.data.objects.new(name, c); col.objects.link(o)


green = lambda k, a, bb: np.array(a) + (np.array(bb) - np.array(a)) * rng.random((k, 1)) ** 1.3
k = int(150000 * min(1, scale * 1.4)); xy = np.stack([EDGE + .02 + 2.6 * rng.random(k), -1.2 + 8.2 * rng.random(k)], 1); xy[:, 0] += .02 * np.sin(xy[:, 1] * 9)
strands('lawn', np.c_[xy, np.full(k, -.02)], (.055 + .055 * rng.random(k)) * (.8 + .5 * noise2(xy, 2.2, 5)), rng.normal(0, .42, (k, 2)), .0011 + .0010 * rng.random(k), green(k, (.045, .11, .018), (.17, .27, .055)))
if dirty:
    a, bb = np.array([j[0] for j in joints]), np.array([j[1] for j in joints]); k = int(120000 * min(1, scale * 1.4)); i = rng.integers(0, len(a), k); t = rng.random((k, 1)); p = a[i] + (bb[i] - a[i]) * t + rng.normal(0, .0065, (k, 2)); keep = noise2(p, 1.6, 71) + .12 * rng.random(k) > .44; p = p[keep]; k = len(p)
    strands('moss', np.c_[p, np.full(k, -.012)], .013 + .020 * rng.random(k) ** 2, rng.normal(0, .75, (k, 2)), .0009 + .0008 * rng.random(k), green(k, (.045, .085, .012), (.16, .22, .04)))
    k = 900; i = rng.integers(0, len(a), 46)[rng.integers(0, 46, k)]; t = (np.random.default_rng(3).random(len(a))[i])[:, None]; p = a[i] + (bb[i] - a[i]) * t + rng.normal(0, .012, (k, 2)); strands('weeds', np.c_[p, np.full(k, -.012)], .05 + .11 * rng.random(k), rng.normal(0, .75, (k, 2)), .0016 + .0012 * rng.random(k), green(k, (.05, .12, .02), (.19, .30, .06)))


# ------------------------------------------------------------------ a pot with ornamental grass, and leaves
def lathe(name, profile, mat, seg=96):
    v = [(r * math.cos(2 * math.pi * s / seg), r * math.sin(2 * math.pi * s / seg), z) for r, z in profile for s in range(seg)]; f = [(i * seg + s, i * seg + (s + 1) % seg, (i + 1) * seg + (s + 1) % seg, (i + 1) * seg + s) for i in range(len(profile) - 1) for s in range(seg)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.materials.append(mat); me.shade_smooth(); o = bpy.data.objects.new(name, me); col.objects.link(o); return o


m, n, l = material('clay'); b = bsdf_of(n); tc = n.new('ShaderNodeTexCoord'); c0 = ramp(noise(tc.outputs['Object'], 5, 9, .7), [(.3, (.36, .125, .055, 1)), (.7, (.56, .235, .115, 1))])
l.new(mix(c0, (.62, .52, .42, 1), ramp(noise(tc.outputs['Object'], 9, 9, .75), [(.55, g1(0)), (.75, g1(.6))])), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .85
pot = lathe('pot', [(0, 0), (.150, 0), (.158, .02), (.205, .30), (.208, .31), (.232, .315), (.236, .33), (.236, .385), (.228, .395), (.205, .395), (.198, .36), (0, .355)], m); pot.location = (-.86, 2.62, 0)
soil = np.array([-.86, 2.62, .35]); k = 1500; r = .16 * np.sqrt(rng.random(k)); a = rng.random(k) * 6.283; strands('reed', soil + np.stack([r * np.cos(a), r * np.sin(a), 0 * a], 1), .42 + .42 * rng.random(k), np.stack([np.cos(a), np.sin(a)], 1) * (.15 + .55 * rng.random((k, 1))) + rng.normal(0, .12, (k, 2)), .0022 + .0016 * rng.random(k), green(k, (.09, .19, .04), (.38, .42, .13)), .5, 8)
leaves = []
for name, c in (('l1', (.30, .115, .022, 1)), ('l2', (.42, .23, .045, 1)), ('l3', (.17, .075, .025, 1))): m, n, l = material(name); b = bsdf_of(n); b.inputs['Base Color'].default_value = c; b.inputs['Roughness'].default_value = .6; leaves.append(m)
def leaf(x, y, size, turn, mat):
    v, f = [], []; NU, NV = 11, 5
    for i in range(NU):
        u = i / (NU - 1); half = .30 * math.sin(math.pi * u ** .8) ** .9
        for j in range(NV): s = j / (NV - 1) * 2 - 1; v.append(((u - .5) * size, s * half * size, size * (.10 * abs(s) + .16 * (u - .4) ** 2 * 2 + .03 * math.sin(u * 14 + s * 3))))
    f = [(i * NV + j, i * NV + j + 1, (i + 1) * NV + j + 1, (i + 1) * NV + j) for i in range(NU - 1) for j in range(NV - 1)]; me = bpy.data.meshes.new('leaf'); me.from_pydata(v, [], f); me.materials.append(mat); me.shade_smooth(); o = bpy.data.objects.new('leaf', me); o.location = (x, y, .004); o.rotation_euler = (rng.normal(0, .12), rng.normal(0, .12), turn); col.objects.link(o)
for i in range(58 if dirty else 0): leaf(-1.6 + 2.8 * rng.random(), -.6 + 4.6 * rng.random() ** .8, .055 + .05 * rng.random(), rng.random() * 6.283, leaves[rng.integers(0, 3)])

# a low rendered wall at the back, so that there is a horizon
m, n, l = material('wall'); b = bsdf_of(n); tc = n.new('ShaderNodeTexCoord'); l.new(ramp(noise(tc.outputs['Object'], 1.4, 10, .7), [(.3, (.60, .575, .53, 1)), (.7, (.76, .74, .69, 1))]), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .95; bp = n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .4; l.new(noise(tc.outputs['Object'], 40, 6), bp.inputs['Height']); l.new(bp.outputs['Normal'], b.inputs['Normal'])
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 5.2, .9)); o = bpy.context.object; o.scale = (14, .25, 1.9); bpy.ops.object.transform_apply(scale=True); o.data.materials.append(m)

# ------------------------------------------------------------------ afternoon sun, blue sky
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.9; sun.angle = .012; sun.color = (1, .945, .85); so = bpy.data.objects.new('sun', sun); so.rotation_euler = (math.radians(47), math.radians(8), math.radians(-52)); col.objects.link(so)
w = bpy.data.worlds.new('w'); scene.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (.44, .62, .92, 1); bg.inputs[1].default_value = .62

cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); col.objects.link(co); scene.camera = co; cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 24
pos, aim, roll, cam.lens = (Vector((.20, -1.52, 1.72)), Vector((-.03, 1.06, .0)), 2.7, 18.8) if dirty else (Vector((-.05, -1.60, 1.63)), Vector((-.06, 1.10, .03)), 0.0, 19.8)
co.location = pos; q = (aim - pos).to_track_quat('-Z', 'Y'); co.rotation_euler = (q @ Matrix.Rotation(math.radians(roll), 3, 'Z').to_quaternion()).to_euler()
scene.render.engine = 'CYCLES'; c = scene.cycles; c.device = 'CPU'; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = .025; c.max_bounces = 6; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
scene.render.resolution_x, scene.render.resolution_y = 1200, 1600; scene.render.resolution_percentage = int(100 * scale); scene.view_settings.view_transform = 'AgX'
try: scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception as err: print('look', err)
scene.view_settings.exposure = .16 if dirty else .02; scene.render.image_settings.file_format = 'PNG'; scene.render.filepath = out
t = time.time(); bpy.ops.render.render(write_still=True); print('rendered', state, '%.0f s' % (time.time() - t), flush=True)
