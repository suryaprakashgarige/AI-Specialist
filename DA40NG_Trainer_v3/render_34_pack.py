"""Render 22 targeted part-by-part inspection shots of DA40NG_Trainer_v3.blend (total 34 views)."""
import bpy
from mathutils import Vector
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent / "output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 32
scene.cycles.use_adaptive_sampling = True
scene.cycles.use_denoising = True
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.image_settings.file_format = "PNG"

col = bpy.data.collections.get("06_Studio_Cameras") or scene.collection
floor = bpy.data.objects.get("Studio_Cyclorama_Bowl")

def make_cam(name, loc, target, lens_mm=55.0):
    cdata = bpy.data.cameras.new(name)
    cdata.lens = lens_mm
    cdata.clip_start = 0.04
    cdata.clip_end = 250.0
    cobj = bpy.data.objects.new(name, cdata)
    cobj.location = loc
    direction = Vector(target) - Vector(loc)
    cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    col.objects.link(cobj)
    return cobj

# (name, loc, target, lens_mm, hide_floor)
shots = [
    ("P01_Front_StraightOn",      ( 0.0, 12.8,  0.25), ( 0.0,  0.0, -0.05), 52.0, False),
    ("P02_Rear_StraightOn",       ( 0.0, -13.2, 0.45), ( 0.0, -1.0,  0.05), 52.0, False),
    ("P03_Bottom_Plan_Full",      ( 0.0, -1.4, -14.5), ( 0.0, -1.4,  0.00), 48.0, True),
    ("P04_Nose_Spinner_Close",    ( 0.9,  3.45, 0.22), ( 0.0,  2.32, 0.10), 65.0, False),
    ("P05_Prop_Blade_Carbon",     (-1.2,  3.4,  0.85), (-0.42, 2.24, 0.62), 62.0, False),
    ("P06_Intake_Starboard",      ( 0.85, 3.0,  0.18), ( 0.19, 2.02, 0.05), 68.0, False),
    ("P07_Intake_Port",           (-0.85, 3.0,  0.22), (-0.19, 2.02, 0.06), 68.0, False),
    ("P08_Intake_Chin",           ( 0.75, 2.9, -0.25), ( 0.0,  1.95,-0.12), 65.0, False),
    ("P09_Exhaust_Heatshield",    (-1.15, 1.55,-0.52), (-0.24, 1.38,-0.32), 65.0, False),
    ("P10_NoseGear_WheelPant",    (-1.35, 2.2, -0.62), ( 0.0,  1.76,-0.78), 60.0, False),
    ("P11_MainGear_Left_Macro",   (-2.85, 0.5, -0.58), (-1.35,-0.35,-0.72), 58.0, False),
    ("P12_MainGear_Right_Macro",  ( 2.85, 0.5, -0.58), ( 1.35,-0.35,-0.72), 58.0, False),
    ("P13_Boarding_Stirrup_Steps",( 2.4, -0.95,-0.25), ( 0.55,-0.78,-0.35), 58.0, False),
    ("P14_WingRoot_Fillet_L",     (-2.1,  1.15, 0.45), (-0.65, 0.05,-0.12), 50.0, False),
    ("P15_Wing_FuelCap_Pitot",    (-3.2,  1.65, 0.55), (-2.10, 0.05,-0.02), 52.0, False),
    ("P16_Wing_LandingLight",     (-1.85, 1.65, 0.02), (-1.28, 0.42,-0.16), 70.0, False),
    ("P17_Wing_Flap_Aileron_L",   (-3.6, -2.5,  0.55), (-2.95,-0.65,-0.05), 48.0, False),
    ("P18_Wingtip_Right_Nav",     ( 7.1,  1.6,  0.65), ( 5.55, 0.05, 0.25), 60.0, False),
    ("P19_TTail_Junction_Close",  ( 2.1, -6.1,  1.25), ( 0.0, -4.85, 0.78), 58.0, False),
    ("P20_TailSkid_TieDown",      ( 1.85,-5.2, -0.35), ( 0.0, -4.45,-0.08), 58.0, False),
    ("P21_Canopy_RearWindows",    ( 2.65,-1.55, 0.65), ( 0.35,-1.05, 0.25), 55.0, False),
    ("P22_Cockpit_Console_Close", ( 0.0, -0.05, 0.25), ( 0.0,  0.38,-0.12), 28.0, False),
]

for name, loc, tgt, lens, hide_fl in shots:
    if floor is not None:
        floor.hide_render = hide_fl
    cam = make_cam(name, loc, tgt, lens)
    scene.camera = cam
    out_file = OUT_DIR / f"{name}.png"
    scene.render.filepath = str(out_file)
    bpy.ops.render.render(write_still=True)
    print(f"[RENDERED] {out_file.name}")

if floor is not None:
    floor.hide_render = False
