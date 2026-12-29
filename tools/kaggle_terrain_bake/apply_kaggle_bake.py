"""
Apply Kaggle GPU-baked terrain outputs into SYNC-PILOT Godot 4.8 assets & resync terrain_lod0.glb via Blender 5.3.1.

Run:
    "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --python-exit-code 1 -P c:\AI_Specialist\tools\kaggle_terrain_bake\apply_kaggle_bake.py -- <path_to_sync_pilot_kaggle_baked.zip>
"""
import os, sys, json, shutil, zipfile
import numpy as np
import bpy

argv = sys.argv
zip_arg = argv[argv.index("--") + 1] if "--" in argv else r"c:\AI_Specialist\tools\kaggle_terrain_bake\sync_pilot_kaggle_baked.zip"
assert os.path.isfile(zip_arg), f"Missing baked zip: {zip_arg}"

ASSETS = r"c:\AI_Specialist\sync_pilot_godot\assets"
STAGE = r"c:\AI_Specialist\tools\kaggle_terrain_bake\_staged"
if os.path.isdir(STAGE):
    shutil.rmtree(STAGE)
os.makedirs(STAGE, exist_ok=True)
with zipfile.ZipFile(zip_arg, "r") as zf:
    zf.extractall(STAGE)

SPECS = [
    ("aegis", "aegis_terrain_lod0.glb", -12800.0, 107200.0, 50000.0, 170000.0, 47200.0, 110000.0, 1025),
    ("ironhorn", "ironhorn_terrain_lod0.glb", -112800.0, -12800.0, -50000.0, 50000.0, -62800.0, 0.0, 1025),
]

def sample_bilinear(H, x, z, x0, x1, z0, z1):
    n = H.shape[0]
    u = np.clip((x - x0) / (x1 - x0) * (n - 1), 0.0, n - 1.0001)
    v = np.clip((z - z0) / (z1 - z0) * (n - 1), 0.0, n - 1.0001)
    ix = u.astype(np.int32); iz = v.astype(np.int32)
    fu = u - ix; fv = v - iz
    h0 = H[iz, ix] * (1 - fu) + H[iz, ix + 1] * fu
    h1 = H[iz + 1, ix] * (1 - fu) + H[iz + 1, ix + 1] * fu
    return h0 * (1 - fv) + h1 * fv

for reg, glb_name, x0, x1, z0, z1, cx, cz, gn in SPECS:
    sdir = os.path.join(STAGE, reg)
    ddir = os.path.join(ASSETS, reg)
    bak = os.path.join(STAGE, f"bak_{reg}")
    os.makedirs(bak, exist_ok=True)
    h_src = os.path.join(sdir, f"{reg}_height_1025.f32")
    assert os.path.isfile(h_src), f"Missing {h_src}"
    H = np.fromfile(h_src, dtype=np.float32).reshape(gn, gn)
    # 1. Backup & copy .f32 + .png textures
    for fn in [f"{reg}_height_1025.f32", f"{reg}_albedo.png", f"{reg}_normal.png"]:
        sp = os.path.join(sdir, fn)
        dp = os.path.join(ddir, fn)
        if os.path.isfile(dp):
            shutil.copy2(dp, os.path.join(bak, fn))
        shutil.copy2(sp, dp)
        print(f"  updated {reg}/{fn} ({os.path.getsize(dp)/1e6:.2f} MB)")
    # 2. Import GLB in Blender 5.3.1, displace vertices to exact baked H (preserving km/m scale & UVs!), recompute smooth cross-tile normals
    glb_path = os.path.join(ddir, glb_name)
    shutil.copy2(glb_path, os.path.join(bak, glb_name))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    dx_m = (x1 - x0) / (gn - 1)
    dz_m = (z1 - z0) / (gn - 1)
    gy, gx = np.gradient(H, dz_m, dx_m)  # gy = dH/dz, gx = dH/dx (north-up)
    updated_objs = 0
    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        mw = np.array(ob.matrix_world, dtype=np.float64)
        inv = np.linalg.inv(mw)
        me = ob.data
        nv = len(me.vertices)
        co = np.empty(nv * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        # Convert Blender world (x, y_bl, z_up) -> Godot world (x + cx, -y_bl + cz)
        hom = np.concatenate([co, np.ones((nv, 1))], axis=1)
        wbl = (mw @ hom.T).T[:, :3]
        wx = wbl[:, 0] + cx
        wz = -wbl[:, 1] + cz
        new_h = sample_bilinear(H, wx, wz, x0, x1, z0, z1)
        wbl[:, 2] = new_h
        hom_new = np.concatenate([wbl, np.ones((nv, 1))], axis=1)
        co_new = (inv @ hom_new.T).T[:, :3].astype(np.float32)
        me.vertices.foreach_set("co", co_new.ravel())
        # Seamless cross-tile normals sampled from global eroded gradient (Blender Z-up!)
        sgx = sample_bilinear(gx, wx, wz, x0, x1, z0, z1)
        sgy = sample_bilinear(gy, wx, wz, x0, x1, z0, z1)
        # Godot world normal = (-dH/dx, 1, -dH/dz) -> Blender Z-up = (-dH/dx, +dH/dz, 1)
        wn_bl = np.stack([-sgx, sgy, np.ones_like(sgx)], axis=1)
        wn_bl /= np.maximum(np.linalg.norm(wn_bl, axis=1, keepdims=True), 1e-8)
        # Transform normal into local mesh space (ignore uniform scale)
        rot_inv = inv[:3, :3]
        ln = (rot_inv @ wn_bl.T).T
        ln /= np.maximum(np.linalg.norm(ln, axis=1, keepdims=True), 1e-8)
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
        me.normals_split_custom_set_from_vertices(ln.astype(np.float32).tolist())
        me.update()
        updated_objs += 1
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="NONE",
        export_normals=True,
        export_texcoords=True,
    )
    print(f"  re-exported {glb_name} ({updated_objs} tiles, {os.path.getsize(glb_path)/1e6:.2f} MB)")
print("KAGGLE BAKE IMPORT COMPLETE!")
