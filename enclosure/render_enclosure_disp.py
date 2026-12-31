"""Render enclosure with an e-paper panel placeholder on the lid.
Run: blender -b -P render_enclosure_disp.py -- <outdir> <enclosure_dir>
"""
import bpy, sys, math, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
outdir = argv[0] if argv else "/tmp/opencode/review"
enc = argv[1] if len(argv) > 1 else "/home/cmach_socket/Documents/LCEDA-Pro/projects/monitor/enclosure"
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def mat(name, color, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    return m

def import_stl(path, name, color, rough=0.55):
    bpy.ops.wm.stl_import(filepath=path)
    ob = bpy.context.selected_objects[0]
    ob.name = name
    ob.data.materials.append(mat(name + "_mat", color, rough))
    return ob

base = import_stl(os.path.join(enc, "monitor-enclosure-base.stl"), "base", (0.10, 0.35, 0.75))
lid = import_stl(os.path.join(enc, "monitor-enclosure-lid.stl"), "lid", (0.85, 0.55, 0.12))
for ob in (base, lid):
    ob.location = (ob.location.x - 20.0, ob.location.y - 20.0, ob.location.z + 5.0)

# e-paper panel placeholder (1.54": 31.8 x 37.32 x 0.85)
EPD_X = 5.2
PANEL_C = (EPD_X + 31.8 / 2 - 20.0, -2.0 + 37.32 / 2 - 20.0, 5.0 + 10.6 - 0.6 + 0.43)
bpy.ops.mesh.primitive_cube_add(size=1, location=PANEL_C)
panel = bpy.context.active_object
panel.name = "epd_panel"
panel.scale = (31.8, 37.32, 0.85)
panel.data.materials.append(mat("epd_glass", (0.02, 0.02, 0.025), 0.15))
# active area (27x27) slightly proud, pale paper colour
AA_C = (PANEL_C[0], PANEL_C[1], PANEL_C[2] + 0.431)
bpy.ops.mesh.primitive_cube_add(size=1, location=AA_C)
aa = bpy.context.active_object
aa.name = "epd_aa"
aa.scale = (27.0, 27.0, 0.02)
aa.data.materials.append(mat("epd_aa", (0.86, 0.86, 0.82), 0.35))
# FPC tail placeholder: 12.5 wide, folds from panel bottom (Y=37.52) down to Z~4.4
tail_x = EPD_X + 31.8 - 9.59 - 12.5 / 2 - 20.0
tail_y = -2.0 + 37.32 - 20.0
bpy.ops.mesh.primitive_cube_add(size=1, location=(tail_x, tail_y + 0.9, 5.0 + 10.6 - 0.6 + 0.25))
t1 = bpy.context.active_object
t1.scale = (12.5, 1.8, 0.5)
t1.data.materials.append(mat("fpc", (0.75, 0.45, 0.05), 0.4))
bpy.ops.mesh.primitive_cube_add(size=1, location=(tail_x, tail_y + 1.8, 5.0 + 7.2))
t2 = bpy.context.active_object
t2.scale = (12.5, 0.5, 5.5)
t2.data.materials.append(mat("fpc2", (0.75, 0.45, 0.05), 0.4))

world = bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.9, 0.9, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.7

def add_light(kind, loc, energy, rot=(0, 0, 0)):
    ld = bpy.data.lights.new("L", type=kind)
    ld.energy = energy
    lo = bpy.data.objects.new("L", ld)
    lo.location = loc
    lo.rotation_euler = rot
    scene.collection.objects.link(lo)

add_light("SUN", (20, -20, 40), 3.0, (math.radians(45), 0, math.radians(30)))
add_light("AREA", (-25, -20, 30), 5000, (math.radians(40), 0, math.radians(-35)))
add_light("AREA", (25, 30, 25), 3000, (math.radians(-40), 0, math.radians(0)))

def add_cam(name, loc, look_at=(0, 0, 5), lens=55):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    co = bpy.data.objects.new(name, cd)
    co.location = loc
    d = Vector(look_at) - Vector(loc)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(co)
    return co

scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE'
scene.render.resolution_x = 900
scene.render.resolution_y = 700
scene.render.image_settings.file_format = 'PNG'

cam = add_cam("Cam", (52, -52, 62), (0, 0, 4), 50)
scene.camera = cam
scene.render.filepath = os.path.join(outdir, "enclosure_display_top.png")
bpy.ops.render.render(write_still=True)

# without panel: shows pocket / AA window / tail slot
for ob in (panel, aa, t1, t2):
    ob.hide_render = True
scene.render.filepath = os.path.join(outdir, "enclosure_lid_window.png")
bpy.ops.render.render(write_still=True)

# front view with panel, smaller camera elevation
for ob in (panel, aa, t1, t2):
    ob.hide_render = False
cam.location = (10, -70, 45)
d = Vector((0, 0, 4)) - cam.location
cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = os.path.join(outdir, "enclosure_display_front.png")
bpy.ops.render.render(write_still=True)
print("rendered")
