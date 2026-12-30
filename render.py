import bpy, mathutils, os

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath("tile.glb"))
s = bpy.context.scene
s.render.engine = "CYCLES"
s.cycles.samples = 5
s.cycles.max_bounces = 2
s.render.resolution_x = 1024
s.render.resolution_y = 576
s.render.resolution_percentage = 100
s.world = bpy.data.worlds.new("Day")
s.world.use_nodes = True
nodes = s.world.node_tree.nodes
sky = nodes.new("ShaderNodeTexSky")
sky.sun_elevation = 0.58
sky.sun_rotation = 2.1
sky.sun_disc = False
s.world.node_tree.links.new(sky.outputs[0], nodes["Background"].inputs[0])
nodes["Background"].inputs[1].default_value = 0.28
s.view_settings.look = "AgX - Medium High Contrast"
bpy.ops.object.light_add(type="SUN", rotation=(0.52, 0.47, -0.25))
bpy.context.object.data.energy = 3.3
bpy.ops.object.camera_add()
c = s.camera = bpy.context.object
c.data.lens = 23
for name, pos, target in [
    ("canal", (169, 91, 1.1), (184, 84, 2.4)),
    ("street", (-2, -3, 1.7), (-1, 10, 3)),
    ("overview", (170, -290, 310), (0, 0, 0)),
]:
    c.location = pos
    c.rotation_euler = (
        (mathutils.Vector(target) - c.location).to_track_quat("-Z", "Y").to_euler()
    )
    os.makedirs("cache", exist_ok=True)
    s.render.filepath = os.path.abspath("cache/" + name + ".png")
    bpy.ops.render.render(write_still=True)
    os.replace(s.render.filepath, name + ".png")
