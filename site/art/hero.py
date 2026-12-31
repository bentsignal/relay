# The site's hero: the app's mixer as a graphite panel lying on the page, with the icon's orange
# cable plugged into it and a black one going out. Rendered with a transparent page around it, seen from above and a little
# from the left, so its shadows fall on the site's own background.
#
#   blender -b --factory-startup -P site/art/hero.py -- BUILD wide|tall SCALE SAMPLES
#
# Reads BUILD/screen-{shot,off,dim,lit}.png (hero_pack.py makes them) and writes BUILD/hero-VARIANT-
# panel.png (all but the screen's own light), -shot/-off/-dim/-lit.png (only that light) and .json
# (where the screen's corners are in the picture). hero_pack.py puts them together.
import json
import math
import sys
from math import cos, pi, sin

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

build, variant, scale, samples = sys.argv[sys.argv.index('--') + 1:][:4]
scale, samples = float(scale), int(samples)

# Sizes are in thousands of the screenshot's pixels.
SCREEN = (3.44, 2.0)
FRAME = 0.075
WIDTH, HEIGHT, DEPTH = SCREEN[0] + 2 * FRAME, SCREEN[1] + 2 * FRAME, 0.19
CABLE = 0.074

VIEWS = {
    # canvas in CSS pixels at the design size, pixels per unit at the panel's middle, where that middle is,
    # the side the camera looks from, and how far the panel is turned on the page (degrees)
    'wide': {'canvas': (2160, 1100), 'unit': 243, 'at': (360 + 982, 520), 'from': (-0.33, -0.36, 1), 'turn': -8.5},
    'tall': {'canvas': (900, 860), 'unit': 152, 'at': (195 + 300, 320 + 182), 'from': (-0.33, -0.38, 1), 'turn': -8.5},
}
view = VIEWS[variant]
DISTANCE = 8.5

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def linear(hexed):
    channel = lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return tuple(channel(int(hexed[i:i + 2], 16) / 255) for i in (0, 2, 4)) + (1,)


def material(name, colour, metal=0.0, rough=0.4, coat=0.0, grain=0.0, stretch=(1, 1, 1), noise=90):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    p = nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = linear(colour)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Coat Roughness'].default_value = 0.18
    if grain:
        where = nodes.new('ShaderNodeTexCoord')
        mapping = nodes.new('ShaderNodeMapping')
        mapping.inputs['Scale'].default_value = stretch
        texture = nodes.new('ShaderNodeTexNoise')
        texture.inputs['Scale'].default_value = noise
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = grain
        bump.inputs['Distance'].default_value = 0.004
        link(where.outputs['Object'], mapping.inputs['Vector'])
        link(mapping.outputs['Vector'], texture.inputs['Vector'])
        link(texture.outputs[0], bump.inputs['Height'])
        link(bump.outputs['Normal'], p.inputs['Normal'])
    return m


graphite = material('graphite', '2a2f34', 0.75, 0.36, 0.1, 0.10, (2, 90, 20), 6)
seam = material('seam', '050607', 0.0, 0.5)
rubber = material('rubber', '15171a', 0.0, 0.5, 0, 0.1)
chrome = material('chrome', 'd8dadc', 1.0, 0.16)
steel = material('steel', '777a7d', 0.95, 0.28)
orange = material('orange', 'f04a14', 0.0, 0.36, 0.25, 0.05)
black = material('black', '141517', 0.0, 0.32, 0.45, 0.04)


def put(name, data, m):
    o = bpy.data.objects.new(name, data)
    scene.collection.objects.link(o)
    o.data.materials.append(m)
    return o


def box(name, w, h, d, radius, bevel, m, z):
    """A rounded slab standing on z."""
    points = []
    for sx, sy, start in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
        for i in range(25):
            a = (start + i / 24) * pi / 2
            points.append((sx * (w / 2 - radius) + radius * cos(a), sy * (h / 2 - radius) + radius * sin(a)))
    n = len(points)
    verts = [(x, y, z) for x, y in points] + [(x, y, z + d) for x, y in points]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces += [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    o = put(name, mesh, m)
    if bevel:
        mod = o.modifiers.new('bevel', 'BEVEL')
        mod.width, mod.segments, mod.harden_normals = bevel, 6, True
    o.modifiers.new('normals', 'WEIGHTED_NORMAL').keep_sharp = True
    return o


def turned(name, profile, origin, axis, m, n=96):
    """A lathed part: (radius, distance along the axis) pairs."""
    verts = [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), d) for r, d in profile for i in range(n)]
    faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
             for j in range(len(profile) - 1) for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    o = put(name, mesh, m)
    o.location = origin
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = Vector(axis).to_track_quat('Z', 'Y')
    return o


def ring(radius, start, end, lip=0.008):
    """The profile of a ring with rounded edges."""
    out = [(0.0001, start)]
    out += [(radius - lip + lip * sin(a), start + lip - lip * cos(a)) for a in [pi / 2 * i / 5 for i in range(6)]]
    out += [(radius - lip + lip * cos(a), end - lip + lip * sin(a)) for a in [pi / 2 * i / 5 for i in range(6)]]
    return out + [(0.0001, end)]


def plug(at, axis, band):
    """A chrome jack in the panel's side with the cable's plug in it; `at` is on the side, `axis` out of it,
    `band` the ring that marks it."""
    for radius, start, end, m, lip in (
            (0.091, -0.01, 0.036, chrome, 0.014), (0.066, 0.03, 0.055, steel, 0.006),
            (0.081, 0.04, 0.20, rubber, 0.02), (0.0825, 0.158, 0.176, band, 0.004)):
        turned('plug', ring(radius, start, end, lip), at, axis, m)
    for i in range(5):
        turned('collar', ring(0.0815 - 0.0012 * i, 0.206 + 0.026 * i, 0.226 + 0.026 * i, 0.008), at, axis, rubber)
    turned('sleeve', ring(0.0765, 0.19, 0.335, 0.004), at, axis, rubber)


def cable(points, m):
    curve = bpy.data.curves.new('cable', 'CURVE')
    curve.dimensions, curve.resolution_u = '3D', 48
    curve.bevel_depth, curve.bevel_resolution = CABLE, 12
    spline = curve.splines.new('BEZIER')
    spline.bezier_points.add(len(points) - 1)
    for p, (co, left, right) in zip(spline.bezier_points, points):
        p.handle_left_type = p.handle_right_type = 'FREE'
        p.co, p.handle_left, p.handle_right = co, left, right
    put('cable', curve, m)


# The panel, a dark seam, and the screen in it.
LIFT = 0.05
box('panel', WIDTH, HEIGHT, DEPTH, 0.13, 0.022, graphite, LIFT)
box('foot', WIDTH - 0.25, HEIGHT - 0.25, LIFT, 0.05, 0, seam, 0)
top = LIFT + DEPTH
box('seam', SCREEN[0] + 0.016, SCREEN[1] + 0.016, 0.0015, 0.062, 0, seam, top)

glass = box('screen', SCREEN[0], SCREEN[1], 0.003, 0.055, 0, seam, top)
uv = glass.data.uv_layers.new()
for loop in glass.data.loops:
    v = glass.data.vertices[loop.vertex_index].co
    uv.data[loop.index].uv = (v.x / SCREEN[0] + 0.5, v.y / SCREEN[1] + 0.5)
face = bpy.data.materials.new('screen')
face.use_nodes = True
texture = face.node_tree.nodes.new('ShaderNodeTexImage')
texture.interpolation = 'Cubic'
images = {k: bpy.data.images.load(f'{build}/screen-{k}.png') for k in ('shot', 'off', 'dim', 'lit')}
texture.image = images['shot']
glow = face.node_tree.nodes['Principled BSDF']
glow.inputs['Base Color'].default_value = (0.004, 0.004, 0.005, 1)
glow.inputs['Roughness'].default_value = 0.16
glow.inputs['Specular IOR Level'].default_value = 0.35
glow.inputs['Emission Strength'].default_value = 0
face.node_tree.links.new(texture.outputs['Color'], glow.inputs['Emission Color'])
glass.data.materials.clear()
glass.data.materials.append(face)

# The orange cable comes in from the left of the page, lying on it, up into the panel's side. The black
# one goes out at the far corner and off the page: to the right, or off the top where the page is tall.
side = LIFT + DEPTH / 2
lying = CABLE + 0.002
x0 = -WIDTH / 2
if variant == 'wide':
    y0 = -0.74
    plug((x0, y0, side), (-1, 0, 0), orange)
    a = (x0 - 0.30, y0, side)
    cable([
        (a, (x0, y0, side), (x0 - 0.62, y0, side)),
        ((-2.86, -1.13, lying), (-2.60, -0.95, lying), (-3.18, -1.35, lying)),
        ((-4.15, -1.20, lying), (-3.70, -1.40, lying), (-4.75, -0.93, lying)),
        ((-7.6, -1.0, lying), (-6.4, -0.5, lying), (-8.6, -1.4, lying)),
    ], orange)
    x0, y0 = WIDTH / 2, 0.68
    plug((x0, y0, side), (1, 0, 0), chrome)
    cable([
        ((x0 + 0.30, y0, side), (x0, y0, side), (x0 + 0.62, y0, side)),
        ((3.15, 0.92, lying), (2.82, 0.76, lying), (3.60, 1.14, lying)),
        ((5.0, 1.15, lying), (4.3, 1.32, lying), (5.8, 0.96, lying)),
        ((9.0, 1.3, lying), (7.5, 0.7, lying), (10.0, 1.7, lying)),
    ], black)
else:
    x0, y0 = -0.42, -HEIGHT / 2
    plug((x0, y0, side), (0, -1, 0), orange)
    cable([
        ((x0, y0 - 0.30, side), (x0, y0, side), (x0, y0 - 0.56, side)),
        ((-1.20, -1.83, lying), (-0.76, -1.90, lying), (-1.68, -1.75, lying)),
        ((-2.6, -1.50, lying), (-2.12, -1.50, lying), (-3.3, -1.50, lying)),
        ((-5.6, -2.2, lying), (-4.6, -1.9, lying), (-6.6, -2.5, lying)),
    ], orange)
    x0, y0 = 0.62, HEIGHT / 2
    plug((x0, y0, side), (0, 1, 0), chrome)
    cable([
        ((x0, y0 + 0.30, side), (x0, y0, side), (x0, y0 + 0.62, side)),
        ((0.84, 2.45, lying), (0.70, 2.08, lying), (1.02, 2.92, lying)),
        ((0.9, 4.2, lying), (1.1, 3.6, lying), (0.7, 4.8, lying)),
        ((1.2, 7.0, lying), (0.6, 6.0, lying), (1.8, 8.0, lying)),
    ], black)

bpy.ops.mesh.primitive_plane_add(size=60)
page = bpy.context.object
page.is_shadow_catcher = True


def light(at, target, power, w, h, colour):
    data = bpy.data.lights.new('light', 'AREA')
    data.energy, data.shape, data.size, data.size_y, data.color = power, 'RECTANGLE', w, h, colour
    o = bpy.data.objects.new('light', data)
    scene.collection.objects.link(o)
    o.location = at
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = (Vector(at) - Vector(target)).to_track_quat('Z', 'Y')
    return o


lights = [
    light((-3.2, 4.6, 5.2), (-0.5, 0, 0), 420, 4.5, 2.2, (1, 0.95, 0.88)),   # the window over the desk
    light((-7.5, 0.5, 2.6), (-2, -0.5, 0), 90, 1.0, 4.0, (0.86, 0.93, 1)),   # an edge along the left side
    light((5.5, -1.0, 3.5), (1, 0, 0), 50, 1.5, 4.0, (1, 0.86, 0.74)),
]
world = scene.world = bpy.data.worlds.new('world')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.05, 0.055, 0.062, 1)

# The camera looks at the panel's middle; shifting the lens puts that where the page wants it.
direction = Vector(view['from']).normalized()
data = bpy.data.cameras.new('camera')
camera = bpy.data.objects.new('camera', data)
scene.collection.objects.link(camera)
centre = Vector((0, 0, top))
camera.location = centre + direction * DISTANCE
camera.rotation_mode = 'QUATERNION'
turn = math.radians(view['turn'])
right = Vector((-sin(turn), cos(turn), 0)).cross(direction).normalized()
camera.rotation_quaternion = Matrix((right, direction.cross(right), direction)).transposed().to_quaternion()
scene.camera = camera
w, h = view['canvas']
data.sensor_fit, data.sensor_width = 'HORIZONTAL', 36
data.lens = 36 * DISTANCE * view['unit'] / w
data.shift_x = -(view['at'][0] - w / 2) / w
data.shift_y = (view['at'][1] - h / 2) / w

render = scene.render
render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX', 'CUDA', 'METAL'):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = 'GPU'
            break
    except TypeError:
        pass
scene.cycles.samples = samples
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.cycles.sample_clamp_indirect = 3
render.film_transparent = True
render.resolution_x, render.resolution_y = round(w * scale), round(h * scale)
render.image_settings.file_format = 'PNG'
render.image_settings.color_mode = 'RGBA'
render.image_settings.color_depth = '16'
scene.view_settings.view_transform = 'Standard'

bpy.context.view_layer.update()
corners = []
for sx, sy in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
    p = world_to_camera_view(scene, camera, Vector((sx * SCREEN[0] / 2, sy * SCREEN[1] / 2, top + 0.003)))
    corners.append((p.x, 1 - p.y))
json.dump({'canvas': view['canvas'], 'corners': corners}, open(f'{build}/hero-{variant}.json', 'w'))

render.filepath = f'{build}/hero-{variant}-panel.png'
bpy.ops.render.render(write_still=True)

# The screen's own light, exactly the screenshot's colours: everything else dark, nothing to denoise.
for o in lights:
    o.hide_render = True
page.hide_render = True
world.node_tree.nodes['Background'].inputs[1].default_value = 0
glow.inputs['Emission Strength'].default_value = 1
scene.cycles.use_denoising = False
scene.cycles.use_adaptive_sampling = False
scene.cycles.samples = min(samples, 96)
scene.cycles.max_bounces = 0
scene.cycles.pixel_filter_type = 'BLACKMAN_HARRIS'
scene.cycles.filter_width = 1.2
for name, image in images.items():
    texture.image = image
    render.filepath = f'{build}/hero-{variant}-{name}.png'
    bpy.ops.render.render(write_still=True)
