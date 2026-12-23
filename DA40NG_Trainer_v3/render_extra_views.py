"""Render 5 extra inspection angles of DA40NG_Trainer_v3.blend for Gemini verification PDF."""
import bpy
from mathutils import Vector
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent / "output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 48
scene.cycles.use_adaptive_sampling = True
scene.cycles.use_denoising = True
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.render.image_settings.file_format = "PNG"

col = bpy.data.collections.get("06_Studio_Cameras") or scene.collection

def make_cam(name, loc, target, lens_mm=55.0):
    cdata = bpy.data.cameras.new(name)
    cdata.lens = lens_mm
    cdata.clip_start = 0.05
    cdata.clip_end = 250.0
    cobj = bpy.data.objects.new(name, cdata)
    cobj.location = loc
    direction = Vector(target) - Vector(loc)
    cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    col.objects.link(cobj)
    return cobj

extra_cams = [
    ("Extra_Tail_Empennage", (3.6, -7.8, 1.35), (0.0, -4.65, 0.35), 55.0),
    ("Extra_Wingtip_Left_Nav", (-7.1, 1.6, 0.65), (-5.55, 0.05, 0.25), 60.0),
    ("Extra_Underbelly_Gear", (4.2, 1.8, -0.82), (0.0, -0.45, -0.35), 45.0),
    ("Extra_Cockpit_RearView", (-0.28, 0.68, 0.38), (0.05, -0.65, -0.02), 22.0),
    ("Extra_Left_Side_Profile", (-13.2, -1.4, 0.10), (0.0, -1.4, -0.08), 68.0),
]

for name, loc, tgt, lens in extra_cams:
    cam = make_cam(name, loc, tgt, lens)
    scene.camera = cam
    out_file = OUT_DIR / f"{name}.png"
    scene.render.filepath = str(out_file)
    bpy.ops.render.render(write_still=True)
    print(f"[RENDERED] {out_file.name}")
