# The app's screenshot on a tilted plane, seen through a lens with depth of field, on a transparent
# background: the right side of the picture that is shared (og.html puts the words beside it).
#
#   blender -b --factory-startup -P site/art/scene.py -- SCREENSHOT OUT.png [WIDTH HEIGHT]
import math
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
shot, out = args[0], args[1]
width, height = (int(args[2]), int(args[3])) if len(args) > 3 else (2400, 1260)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# The screenshot, its own colours exactly: an emission plane, no lights, the Standard view.
image = bpy.data.images.load(shot)
aspect = image.size[0] / image.size[1]
bpy.ops.mesh.primitive_plane_add(size=1)
plane = bpy.context.object
plane.scale = (4.3, 4.3 / aspect, 1)
plane.rotation_euler = (math.radians(90 - 6), math.radians(2), math.radians(-34))
plane.location = (1.45, 0.75, -0.03)

material = bpy.data.materials.new('shot')
material.use_nodes = True
nodes, links = material.node_tree.nodes, material.node_tree.links
nodes.clear()
texture = nodes.new('ShaderNodeTexImage')
texture.image = image
texture.interpolation = 'Cubic'
emit = nodes.new('ShaderNodeEmission')
clear = nodes.new('ShaderNodeBsdfTransparent')
mix = nodes.new('ShaderNodeMixShader')
output = nodes.new('ShaderNodeOutputMaterial')
links.new(texture.outputs['Color'], emit.inputs['Color'])
# The window's left side fades out, so no edge shows where the picture meets the ground.
coords = nodes.new('ShaderNodeTexCoord')
split = nodes.new('ShaderNodeSeparateXYZ')
ramp = nodes.new('ShaderNodeMapRange')
ramp.interpolation_type = 'SMOOTHERSTEP'
ramp.inputs['From Min'].default_value = 0.0
ramp.inputs['From Max'].default_value = 0.3
fade = nodes.new('ShaderNodeMath')
fade.operation = 'MULTIPLY'
links.new(coords.outputs['UV'], split.inputs[0])
links.new(split.outputs['X'], ramp.inputs['Value'])
links.new(texture.outputs['Alpha'], fade.inputs[0])
links.new(ramp.outputs['Result'], fade.inputs[1])
links.new(fade.outputs[0], mix.inputs['Fac'])
links.new(clear.outputs[0], mix.inputs[1])
links.new(emit.outputs[0], mix.inputs[2])
links.new(mix.outputs[0], output.inputs['Surface'])
plane.data.materials.append(material)

# The camera looks along +Y; it focuses a little left of the window's middle, so the far side softens.
camera_data = bpy.data.cameras.new('camera')
camera_data.lens = 50
camera_data.sensor_width = 36
camera_data.dof.use_dof = True
camera_data.dof.aperture_fstop = 0.14
camera = bpy.data.objects.new('camera', camera_data)
scene.collection.objects.link(camera)
camera.location = (0, -4.2, 0)
camera.rotation_euler = (math.radians(90), 0, 0)
scene.camera = camera
bpy.context.view_layer.update()
focus = plane.matrix_world @ Vector((-0.3, 0.0, 0))
camera_data.dof.focus_distance = (focus - camera.location).dot(Vector((0, 1, 0)))

world = bpy.data.worlds.new('world')
world.color = (0, 0, 0)
scene.world = world

scene.render.engine = 'CYCLES'
cycles = scene.cycles
cycles.samples = int(__import__('os').environ.get('OG_SAMPLES', 256))
cycles.use_denoising = True
prefs = bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX', 'CUDA'):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            cycles.device = 'GPU'
            break
    except TypeError:
        pass
scene.render.film_transparent = True
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.render.resolution_x, scene.render.resolution_y = width, height
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
