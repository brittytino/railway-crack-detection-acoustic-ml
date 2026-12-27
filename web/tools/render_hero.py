"""
Renders the hero scene: Tapper on a rail at blue hour. One unit is about 4.4 cm.

    python web/tools/render_hero.py OUT_DIR [wide|tall] [scale %] [samples]

Needs Blender's Python module (pip install bpy==4.2.0, Python 3.11), which the
website itself does not use. Writes a background and a separate, transparent Tapper.
"""

import math
import random
import re
import sys

import bpy
from mathutils import Vector, noise

OUT, SHAPE = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "wide"
SCALE, SAMPLES = int(sys.argv[3]) if len(sys.argv) > 3 else 100, int(sys.argv[4]) if len(sys.argv) > 4 else 128
RAIL = "M84 40H156Q180 40 180 64V96Q180 112 164 115L146 119Q137 122 137 134V186Q137 200 152 204L178 211Q188 214 188 222V226Q188 232 182 232H58Q52 232 52 226V222Q52 214 62 211L88 204Q103 200 103 186V134Q103 122 94 119L76 115Q60 112 60 96V64Q60 40 84 40Z"

bpy.ops.wm.read_factory_settings(use_empty=True)
scene, col = bpy.context.scene, bpy.context.scene.collection
random.seed(4)


def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1]


def material(name, color, rough=0.5, metal=0.0, coat=0.0, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = srgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.12
    if emit:
        b.inputs["Emission Color"].default_value = srgb(color)
        b.inputs["Emission Strength"].default_value = emit
    return m


def outline(path):
    """Points of an SVG path that uses M H V L Q Z."""
    pts, x, y = [], 0, 0
    for op, args in re.findall(r"([MHVLQZ])([^MHVLQZ]*)", path):
        n = [float(v) for v in args.split()]
        if op == "H": x = n[0]; pts.append((x, y))
        elif op == "V": y = n[0]; pts.append((x, y))
        elif op in "ML": x, y = n; pts.append((x, y))
        elif op == "Q":
            for i in range(1, 11):
                t = i / 10
                pts.append(((1 - t) ** 2 * x + 2 * t * (1 - t) * n[0] + t * t * n[2], (1 - t) ** 2 * y + 2 * t * (1 - t) * n[1] + t * t * n[3]))
            x, y = n[2:]
    out = []
    for p in pts:
        if not out or math.dist(p, out[-1]) > 0.5:
            out.append(p)
    return out[:-1] if math.dist(out[0], out[-1]) < 0.5 else out


def at(px, py, z=0.0):
    """Mascot drawing coordinates to the scene; feet at height 0, z towards the camera."""
    return Vector(((px - 120) / 100, -z, (232 - py) / 100))


def add(name, data, mat=None, where=None):
    o = bpy.data.objects.new(name, data)
    if mat: data.materials.append(mat)
    if where is not None: o.location = where
    col.objects.link(o)
    return o


def slab(name, pts, depth, bevel, mat):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions, c.fill_mode, c.extrude, c.bevel_depth, c.bevel_resolution, c.offset = "2D", "BOTH", depth / 2 - bevel, bevel, 5, -bevel
    s = c.splines.new("POLY")
    s.points.add(len(pts) - 1)
    for p, (x, y) in zip(s.points, pts): p.co = ((x - 120) / 100, (232 - y) / 100, 0, 1)
    s.use_cyclic_u = True
    o = add(name, c, mat)
    o.rotation_euler = (math.pi / 2, 0, 0)
    return o


def tube(name, pts, radius, mat):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.use_fill_caps = "3D", radius, 8, True
    s = c.splines.new("NURBS")
    s.points.add(len(pts) - 1)
    for p, v in zip(s.points, pts): p.co = (*v, 1)
    s.use_endpoint_u, s.order_u, s.resolution_u = True, 3, 24
    made = [add(name, c, mat)]
    for v in (pts[0], pts[-1]): made.append(ball(name + "-end", v, (radius,) * 3, mat))
    return made


def ball(name, where, size, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, location=where)
    o = bpy.context.object
    o.name, o.scale = name, size
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return o


def box(name, where, size, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=where)
    o = bpy.context.object
    o.name, o.scale = name, size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    if bevel:
        m = o.modifiers.new("round", "BEVEL")
        m.width, m.segments = bevel, 6
        bpy.ops.object.shade_smooth()
    return o


# --- Tapper -----------------------------------------------------------------
yellow = material("yellow", "#FFB400", 0.3, coat=0.5)
ink = material("ink", "#0E1318", 0.3, coat=0.4)
rubber = material("rubber", "#1B232B", 0.6)
white = material("white", "#F4F7F8", 0.4)
steel = material("steel", "#9AA8B3", 0.25, 1.0)
wood = material("wood", "#A8652A", 0.5)
D = 0.62
hero = [slab("body", outline(RAIL), D, 0.05, yellow)]
hero.append(box("band", at(120, 158), (0.36, D + 0.03, 0.13), white, 0.02))
for ex in (98, 142):
    hero.append(ball("eye", at(ex, 77, D / 2 - 0.01), (0.1, 0.05, 0.128), ink))
    hero.append(ball("glint", at(ex + 3.5, 71.5, D / 2 + 0.034), (0.032, 0.012, 0.032), material("glint", "#FFFFFF", 0.3, emit=0.9)))
hero += tube("smile", [at(109, 96, D / 2 + 0.005), at(114, 102, D / 2 + 0.01), at(126, 102, D / 2 + 0.01), at(131, 96, D / 2 + 0.005)], 0.026, ink)
hero += tube("band-top", [at(57, 74), at(57, 40), at(76, 21), at(120, 15), at(164, 21), at(183, 40), at(183, 74)], 0.048, ink)
for sx, side in ((54, -1), (186, 1)):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.235, depth=0.17, location=at(sx, 77), rotation=(0, math.pi / 2, 0), vertices=64)
    cup = bpy.context.object
    cup.data.materials.append(ink)
    m = cup.modifiers.new("round", "BEVEL"); m.width, m.segments = 0.06, 6
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_torus_add(location=at(sx - side * 7.5, 77), rotation=(0, math.pi / 2, 0), major_radius=0.17, minor_radius=0.06, major_segments=64)
    pad = bpy.context.object; pad.data.materials.append(rubber); bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(radius=0.12, depth=0.02, location=at(sx + side * 9, 77), rotation=(0, math.pi / 2, 0), vertices=48)
    disc = bpy.context.object; disc.data.materials.append(steel)
    hero += [cup, pad, disc]
hero += tube("arm-l", [at(104, 152, 0.05), at(80, 150, 0.12), at(66, 164, 0.2), at(68, 186, 0.22)], 0.042, ink)
hero += tube("arm-r", [at(136, 152, 0.05), at(152, 148, 0.14), at(162, 152, 0.24), at(170, 158, 0.3)], 0.042, ink)
hero.append(ball("hand", at(170, 158, 0.3), (0.085,) * 3, ink))
grip, end = at(163, 173, 0.3), at(214, 76, 0.3)
hero += tube("handle", [grip, grip.lerp(end, 0.5), end], 0.034, wood)
head = box("hammer", end, (0.34, 0.17, 0.17), steel, 0.035)
head.rotation_euler = (0, math.radians(28), 0)
hero.append(head)

# --- Track ------------------------------------------------------------------
rust = material("rust", "#5B4537", 0.7, 0.3)
top = material("polished", "#C9D3DA", 0.16, 1.0)
concrete = material("concrete", "#8C949A", 0.85)
section = [((x - 120) * 0.0125, (232 - y) * 0.0205) for x, y in outline(RAIL)]
H = max(y for _, y in section)
LONG = 6000


def rail_at(x):
    n = len(section)
    verts = [(x + a, yy, b - H) for yy in (-40, LONG) for a, b in section]
    mesh = bpy.data.meshes.new("rail")
    mesh.from_pydata(verts, [], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])
    mesh.materials.append(rust); mesh.materials.append(top)
    for i, f in enumerate(mesh.polygons):
        f.use_smooth = True
        f.material_index = int((section[i][1] + section[(i + 1) % n][1]) / 2 > H - 0.12)
    add("rail", mesh)


GAUGE = 33
rail_at(0); rail_at(-GAUGE)
floor = -H - 0.4
for i in range(-2, 160):
    box("sleeper", (-GAUGE / 2, 3 + i * 13.6, floor - 1.9), (59, 5.6, 4.2), concrete, 0.25 if i < 12 else 0)
    if i < 40:
        for x in (0, -GAUGE):
            for s in (-1, 1): box("clip", (x + s * 1.75, 3 + i * 13.6, floor + 0.45), (1.2, 1.8, 0.7), steel, 0.12)

stone = []
for k, c in enumerate(("#6E7880", "#828B92", "#5C666F", "#98A0A5", "#74706C")):
    for v in range(3):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1)
        o = bpy.context.object
        for p in o.data.vertices:
            p.co *= 0.74 + 0.5 * noise.noise(p.co * 0.9 + Vector((k * 7, v * 5, 0))) + 0.1 * noise.noise(p.co * 3 + Vector((v, k, 3)))
        o.data.materials.append(material("stone", c, 0.88))
        o.hide_render = True
        o.location.z = -900
        stone.append(o.data)
for _ in range(15000):
    y = -12 + 420 * random.random() ** 2.2
    x = -GAUGE / 2 + random.uniform(-1, 1) * (62 + y * 0.12)
    if min(abs(x), abs(x + GAUGE)) < 2.3: continue
    o = bpy.data.objects.new("stone", random.choice(stone))
    s = random.uniform(0.65, 1.35)
    o.scale = (s, s * random.uniform(0.8, 1.2), s * 0.8)
    o.rotation_euler = [random.uniform(0, 6.28) for _ in range(3)]
    o.location = (x, y, floor - random.uniform(0.7, 2.1))
    col.objects.link(o)
ground = material("ground", "#4C555C", 0.95)
box("ground", (0, 9000, floor - 3.6), (60000, 24000, 1), ground)

# --- Train, posts, hills ------------------------------------------------------
livery, glass = material("livery", "#17344A", 0.35, coat=0.6), material("glass", "#0A1016", 0.08, coat=1)
lamp = material("lamp", "#FFE3B0", emit=260)
TY = 860
box("train", (-GAUGE / 2, TY + 500, 45), (66, 1000, 74), livery, 11)
box("screen", (-GAUGE / 2, TY - 0.8, 60), (52, 4, 24), glass, 3)
box("stripe", (-GAUGE / 2, TY - 0.6, 32), (60, 3, 5), yellow, 1)
for x in (-22, 22): ball("lamp", (-GAUGE / 2 + x, TY - 3, 22), (4.4, 1.5, 4.4), lamp)
ball("lamp", (-GAUGE / 2, TY - 3, 79), (3, 1.5, 3), lamp)
post = material("post", "#1E2A35", 0.6, 0.5)
for i in range(6):
    y = 1250 + i * 900
    for side in (-1, 1):
        x = -GAUGE / 2 + side * 78
        box("post", (x, y, 78), (4, 4, 170), post)
        box("arm", (x - side * 34, y, 142), (68, 1.6, 1.6), post)
for z in (118, 142): box("wire", (-GAUGE / 2, 3000, z), (0.5, 6000, 0.5), post)


def ridge(dist, height, color, seed, rough):
    n, w = 500, dist * 2.4
    verts, faces = [], []
    for i in range(n + 1):
        t = i / n
        h = sum(noise.noise(Vector((t * rough * 2 ** o, seed, o * 9.1))) * 0.55 ** o for o in range(7))
        verts += [((t - 0.5) * w, dist, -60), ((t - 0.5) * w, dist, height * (0.55 + 0.75 * h))]
    for i in range(n): faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    mesh = bpy.data.meshes.new("ridge")
    mesh.from_pydata(verts, [], faces)
    m = bpy.data.materials.new("haze")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    out, e, ramp = t.nodes.new("ShaderNodeOutputMaterial"), t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeValToRGB")
    geo, sep, rng = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeSeparateXYZ"), t.nodes.new("ShaderNodeMapRange")
    rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = 0, height
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = srgb("#C79A86"), srgb(color)
    ramp.color_ramp.elements[1].position = 0.75
    for a, b in ((geo.outputs["Position"], sep.inputs[0]), (sep.outputs["Z"], rng.inputs["Value"]), (rng.outputs[0], ramp.inputs[0]),
                 (ramp.outputs[0], e.inputs[0]), (e.outputs[0], out.inputs[0])): t.links.new(a, b)
    mesh.materials.append(m)
    add("ridge", mesh)


ridge(30000, 4300, "#6C87A3", 2.3, 5)
ridge(19000, 2000, "#48657F", 7.7, 7)
ridge(11000, 720, "#2C465C", 4.1, 11)
ridge(6500, 210, "#1B2F40", 9.4, 26)

# --- Sky ----------------------------------------------------------------------
world = scene.world = bpy.data.worlds.new("sky")
world.use_nodes = True
t = world.node_tree
bg = t.nodes["Background"]
coord, sep, ramp = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeSeparateXYZ"), t.nodes.new("ShaderNodeValToRGB")
cr = ramp.color_ramp
for pos, c in ((0.0, "#F2A56B"), (0.045, "#F0B48A"), (0.09, "#A793A6"), (0.16, "#5D7FA6"), (0.29, "#28527F"), (1.0, "#12304F")):
    e = cr.elements.new(pos); e.color = srgb(c)
cr.elements.remove(cr.elements[0]) if cr.elements[0].color[0] == 0 else None
last = [e for e in cr.elements if tuple(e.color)[:3] == (1, 1, 1)]
if last: cr.elements.remove(last[0])
maps, cloud, mask, mix = t.nodes.new("ShaderNodeMapping"), t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeValToRGB"), t.nodes.new("ShaderNodeMixRGB")
maps.inputs["Scale"].default_value = (1.6, 1.6, 11)
cloud.inputs["Scale"].default_value, cloud.inputs["Detail"].default_value, cloud.inputs["Roughness"].default_value = 2.1, 9, 0.56
mask.color_ramp.elements[0].position, mask.color_ramp.elements[1].position = 0.5, 0.74
mask.color_ramp.elements[1].color = (0.62, 0.62, 0.62, 1)
mix.inputs[2].default_value = srgb("#F6C7A6")
for a, b in ((coord.outputs["Generated"], sep.inputs[0]), (sep.outputs["Z"], ramp.inputs[0]), (coord.outputs["Generated"], maps.inputs[0]),
             (maps.outputs[0], cloud.inputs["Vector"]), (cloud.outputs["Fac"], mask.inputs[0]), (mask.outputs[0], mix.inputs[0]),
             (ramp.outputs[0], mix.inputs[1]), (mix.outputs[0], bg.inputs[0])): t.links.new(a, b)
bg.inputs[1].default_value = 0.9


def sun(name, color, power, angle, rot):
    l = bpy.data.lights.new(name, "SUN")
    l.color, l.energy, l.angle = srgb(color)[:3], power, angle
    add(name, l).rotation_euler = [math.radians(v) for v in rot]


sun("low sun", "#FF9A4D", 4.6, 0.03, (-80, 0, -38))   # from behind, right: a warm edge
soft = bpy.data.lights.new("window", "AREA")            # large and cool, from the front left
soft.energy, soft.size, soft.color = 1100, 7, srgb("#F1F5FF")[:3]
o = add("window", soft, where=(-6.5, -9, 6.5))
o.rotation_euler = (Vector((0, 0, 1.1)) - o.location).to_track_quat("-Z", "Y").to_euler()

# --- Camera -------------------------------------------------------------------
cam = bpy.data.cameras.new("cam")
wide = SHAPE == "wide"
o = add("cam", cam, where=(-1.95 if wide else -0.72, -12.4, 1.12))
o.rotation_euler = (math.pi / 2, 0, 0)
cam.clip_end = 90000
scene.camera = o
scene.render.resolution_x, scene.render.resolution_y = (2560, 1440) if wide else (1080, 2000)
cam.sensor_fit = "HORIZONTAL" if wide else "VERTICAL"
cam.lens = 50 if wide else 44
cam.shift_y = 0.075 if wide else 0.1
cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = True, 12.0, 0.3
scene.render.resolution_percentage = SCALE
scene.render.engine = "CYCLES"
c = scene.cycles
c.samples, c.use_denoising, c.denoiser, c.max_bounces, c.sample_clamp_indirect = SAMPLES, True, "OPENIMAGEDENOISE", 6, 4
c.adaptive_threshold = 0.02
scene.view_settings.view_transform, scene.view_settings.look = "AgX", "AgX - Medium High Contrast"
scene.view_settings.exposure = 0.35
scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGBA"

hero_names = {x.name for x in hero}
for part in ("back", "tapper"):
    front = part == "tapper"
    for x in bpy.data.objects:
        if x.type in ("MESH", "CURVE"): x.visible_camera = (x.name in hero_names) == front
    scene.render.film_transparent = front
    scene.render.filepath = f"{OUT}/{SHAPE}-{part}.png"
    bpy.ops.render.render(write_still=True)
