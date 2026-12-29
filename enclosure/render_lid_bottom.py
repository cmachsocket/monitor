import bpy, sys, math, os
from mathutils import Vector
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
outdir = argv[0] if argv else "/tmp/opencode/review"
enc = argv[1] if len(argv) > 1 else "/home/cmach_socket/Documents/LCEDA-Pro/projects/monitor/enclosure"
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.wm.stl_import(filepath=os.path.join(enc, "monitor-enclosure-lid.stl"))
lid = bpy.context.selected_objects[0]
m = bpy.data.materials.new("m"); m.use_nodes = True
m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.85, 0.55, 0.12, 1)
lid.data.materials.append(m)
lid.location = (lid.location.x - 20.0, lid.location.y - 20.0, lid.location.z + 5.0)
world = bpy.data.worlds.new("W"); scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.9, 0.9, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.7
def add_light(kind, loc, energy, rot=(0, 0, 0)):
    ld = bpy.data.lights.new("L", type=kind); ld.energy = energy
    lo = bpy.data.objects.new("L", ld); lo.location = loc; lo.rotation_euler = rot
    scene.collection.objects.link(lo)
add_light("SUN", (20, -20, 40), 3.0, (math.radians(135), 0, math.radians(30)))
add_light("AREA", (-25, -20, -30), 5000, (math.radians(-140), 0, math.radians(-35)))
cd = bpy.data.cameras.new("C"); cd.lens = 50
co = bpy.data.objects.new("C", cd); co.location = (40, -45, -62)
d = Vector((0, 0, 8)) - Vector(co.location)
co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
scene.collection.objects.link(co); scene.camera = co
scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE'
scene.render.resolution_x = 900; scene.render.resolution_y = 700
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.join(outdir, "enclosure_lid_underside.png")
bpy.ops.render.render(write_still=True)
print("rendered")
