"""Render previews for the reworked display/FPC enclosure variant.

Run:
    blender -b -P enclosure/reworked/render_reworked.py -- <outdir> <reworked_dir>
"""
import bpy
import sys
import math
import os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__))
outdir = argv[0] if argv else os.path.join(HERE, "previews")
enc = argv[1] if len(argv) > 1 else HERE
os.makedirs(outdir, exist_ok=True)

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


base = import_stl(os.path.join(enc, "monitor-enclosure-reworked-base.stl"),
                  "base", (0.10, 0.35, 0.72))
lid = import_stl(os.path.join(enc, "monitor-enclosure-reworked-lid.stl"),
                 "lid", (0.86, 0.57, 0.14))
door = import_stl(os.path.join(enc, "monitor-enclosure-reworked-battery-door.stl"),
                  "door", (0.16, 0.42, 0.78))
fpc = import_stl(os.path.join(enc, "fpc-path-validation.stl"),
                 "fpc", (0.92, 0.47, 0.06), 0.38)
for ob in (base, lid, door, fpc):
    ob.location = (ob.location.x - 22.0, ob.location.y - 20.0, ob.location.z)

# rotated panel: 37.32 mm along X, 31.8 mm along Y, 0.85 mm thick
# X 5.0..42.32, Y 4.23..36.03, Z 7.90..8.75
panel_c = (23.66 - 22.0, 20.13 - 20.0, 8.325)
bpy.ops.mesh.primitive_cube_add(size=1, location=panel_c)
panel = bpy.context.active_object
panel.name = "epd_panel"
panel.scale = (37.32, 31.8, 0.85)
panel.data.materials.append(mat("epd_glass", (0.025, 0.028, 0.035), 0.18))
# AA 27x27, slightly above panel surface
bpy.ops.mesh.primitive_cube_add(size=1, location=(20.9 - 22.0, 20.13 - 20.0, 8.755))
aa = bpy.context.active_object
aa.name = "epd_aa"
aa.scale = (27.0, 27.0, 0.02)
aa.data.materials.append(mat("epd_aa", (0.86, 0.87, 0.83), 0.4))

world = bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.88, 0.90, 0.93, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.75


def add_light(kind, loc, energy, rot=(0, 0, 0)):
    ld = bpy.data.lights.new("L", type=kind)
    ld.energy = energy
    lo = bpy.data.objects.new("L", ld)
    lo.location = loc
    lo.rotation_euler = rot
    scene.collection.objects.link(lo)


add_light("SUN", (20, -20, 40), 3.2, (math.radians(42), 0, math.radians(32)))
add_light("AREA", (-25, -20, 30), 5200, (math.radians(40), 0, math.radians(-35)))
add_light("AREA", (25, 30, 25), 3600, (math.radians(-42), 0, 0))
add_light("AREA", (45, -5, 10), 2200, (math.radians(108), 0, math.radians(72)))


def add_cam(name, loc, look_at=(0, 0, 3), lens=52):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    co = bpy.data.objects.new(name, cd)
    co.location = loc
    d = Vector(look_at) - Vector(loc)
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(co)
    return co


scene.render.engine = (
    'BLENDER_EEVEE_NEXT'
    if 'BLENDER_EEVEE_NEXT' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
    else 'BLENDER_EEVEE'
)
scene.render.resolution_x = 1000
scene.render.resolution_y = 760
scene.render.image_settings.file_format = 'PNG'
scene.render.film_transparent = False

cam = add_cam("Cam", (55, -55, 57), (0, 0, 3), 52)
scene.camera = cam
scene.render.filepath = os.path.join(outdir, "preview_display_top.png")
bpy.ops.render.render(write_still=True)

# lower front view showing recessed screen / chamfered aperture / right ear
cam.location = (10, -68, 30)
d = Vector((0, 0, 2.5)) - cam.location
cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = os.path.join(outdir, "preview_display_front.png")
bpy.ops.render.render(write_still=True)

# lid only: show flared AA opening, rotated panel frame, ear and chamber
for ob in (panel, aa, fpc, base, door):
    ob.hide_render = True
cam.location = (52, -52, 58)
d = Vector((0, 0, 3)) - cam.location
cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = os.path.join(outdir, "preview_lid_window.png")
bpy.ops.render.render(write_still=True)

# cutaway: base + panel + FPC, lid hidden, right-side view into loop chamber
for ob in (panel, aa, fpc, base):
    ob.hide_render = False
for ob in (lid, door):
    ob.hide_render = True
cam.location = (63, -24, 23)
d = Vector((17, 0, 3.5)) - cam.location
cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = os.path.join(outdir, "preview_fpc_route.png")
bpy.ops.render.render(write_still=True)

print("rendered to", outdir)
