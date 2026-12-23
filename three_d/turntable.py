"""Blender: puts a 3D model on a lit floor, moves the camera around it and renders the frames.

  blender -b --python three_d/turntable.py -- model.glb out_folder [seconds] [WxH]

Make the .glb from four views of your character (front, left, back, right) with an image-to-3D workflow in ComfyUI's
template library, or model it by hand. Turn the frames into a video with ffmpeg.
"""
import math, os, sys
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
glb, out = os.path.abspath(args[0]), os.path.abspath(args[1])
secs = float(args[2]) if len(args) > 2 else 6
w, h = (int(v) for v in (args[3] if len(args) > 3 else "1080x1920").split("x"))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples, sc.cycles.use_denoising = 96, True
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            break
    except TypeError:
        pass
sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = w, h, 30
sc.render.use_persistent_data = True
sc.render.image_settings.file_format = "PNG"
sc.frame_start, sc.frame_end = 1, round(secs * 30)

bpy.ops.import_scene.gltf(filepath=glb)
meshes = [o for o in sc.objects if o.type == "MESH"]
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo, hi = Vector(map(min, zip(*pts))), Vector(map(max, zip(*pts)))
root = bpy.data.objects.new("root", None)
sc.collection.objects.link(root)
for o in [o for o in sc.objects if o.parent is None and o is not root]:
    o.parent = root
s = 2 / (hi.z - lo.z)
root.scale = (s,) * 3
root.location = (-(lo.x + hi.x) / 2 * s, -(lo.y + hi.y) / 2 * s, -lo.z * s)

bpy.ops.mesh.primitive_plane_add(size=60)
m = bpy.data.materials.new("floor")
m.use_nodes = True
b = m.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (.04, .04, .05, 1), .25
bpy.context.object.data.materials.append(m)
for loc, power, size in (((-3, -3, 4), 400, 2), ((3.5, -2, 2.5), 150, 2), ((0, 4, 3.5), 500, 1.5)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    li = bpy.context.object
    li.data.energy, li.data.size = power, size
    li.rotation_euler = (Vector((0, 0, 1)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 50
sc.collection.objects.link(cam)
sc.camera = cam
for f in range(1, sc.frame_end + 1):
    a = (f - 1) / sc.frame_end * 2 * math.pi - math.pi / 2
    cam.location = (5.2 * math.cos(a), 5.2 * math.sin(a), 1.3 + .25 * math.sin(a))
    cam.rotation_euler = (Vector((0, 0, 1)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)
    # Keep the turn going past half a circle instead of spinning back.
prev = None
for f in range(1, sc.frame_end + 1):
    sc.frame_set(f)
    e = cam.rotation_euler.copy()
    if prev:
        e.make_compatible(prev)
        cam.rotation_euler = e
        cam.keyframe_insert("rotation_euler", frame=f)
    prev = e
sc.render.filepath = os.path.join(out, "")
bpy.ops.render.render(animation=True)
