"""
Section 01 — Master Site & Layout
Builds the airport terrain pad, grass infield, perimeter service road,
drainage ditches, perimeter security fence (posts + angled barbed-wire arms),
and corner boundary markers directly from specs.json.

Usage (Blender CLI):
    blender --background --python 01_site_layout.py -- --save airport_01_site.blend
Or run directly inside Blender's Scripting tab / Blender MCP.
"""

import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SPECS_PATH = os.path.join(SCRIPT_DIR, "specs.json")
COLLECTION_NAME = "01_Site_Layout"


def load_specs():
    with open(SPECS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_or_create_collection(name, parent=None):
    if name in bpy.data.collections:
        col = bpy.data.collections[name]
    else:
        col = bpy.data.collections.new(name)
        target = parent if parent else bpy.context.scene.collection
        target.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def make_pbr_material(name, base_color, roughness=0.85, metallic=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def create_box(name, size_xyz, center_xyz, mat, col):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size_xyz
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center_xyz)
    obj.data.materials.append(mat)
    link_to_collection(obj, col)
    return obj


def build_perimeter_road(site, mat_asphalt, col):
    """Builds a rectangular closed loop perimeter service road slightly above Z=0."""
    w = site["width_x"] - 2.0 * site["service_road_inset"]
    d = site["depth_y"] - 2.0 * site["service_road_inset"]
    rw = site["service_road_width"]
    z = 0.008
    h = 0.016

    # North & South strips
    create_box("ServiceRoad_North", (w, rw, h), (0.0, d / 2.0, z), mat_asphalt, col)
    create_box("ServiceRoad_South", (w, rw, h), (0.0, -d / 2.0, z), mat_asphalt, col)
    # East & West strips
    side_len = max(1.0, d - rw)
    create_box("ServiceRoad_East", (rw, side_len, h), (w / 2.0 - rw / 2.0, 0.0, z), mat_asphalt, col)
    create_box("ServiceRoad_West", (rw, side_len, h), (-w / 2.0 + rw / 2.0, 0.0, z), mat_asphalt, col)


def build_drainage_ditches(site, mat_concrete, col):
    """Shallow concrete-lined drainage channels along the north & south airside infield edges."""
    length = site["width_x"] - 80.0
    channel_w = 2.6
    channel_h = 0.12
    for tag, y in [("Drainage_Airside_South", -198.0), ("Drainage_Airside_North", -128.0)]:
        create_box(tag, (length, channel_w, channel_h), (0.0, y, -0.02), mat_concrete, col)


def build_perimeter_fence(site, mat_galv_steel, mat_wire, col):
    """Single batched mesh for perimeter fence posts, angled barbed-wire arms, and rails."""
    hw = site["width_x"] / 2.0 - site["fence_margin"]
    hd = site["depth_y"] / 2.0 - site["fence_margin"]
    fh = site["fence_height"]
    spacing = 12.0

    post_mesh = bpy.data.meshes.new("Perimeter_Fence_Posts")
    bm = bmesh.new()

    def add_post(px, py, nx, ny):
        # Vertical post
        r = 0.06
        bmesh.ops.create_cube(bm, size=1.0)
        new_verts = bm.verts[-8:]
        for v in new_verts:
            v.co.x = v.co.x * r + px
            v.co.y = v.co.y * r + py
            v.co.z = (v.co.z + 0.5) * fh
        # Outward angled barbed-wire extension arm
        arm_len = 0.45
        bmesh.ops.create_cube(bm, size=1.0)
        arm_verts = bm.verts[-8:]
        for v in arm_verts:
            t = v.co.z + 0.5  # 0 at base of arm, 1 at tip
            v.co.x = px + v.co.x * 0.04 + nx * arm_len * t
            v.co.y = py + v.co.y * 0.04 + ny * arm_len * t
            v.co.z = fh + t * arm_len * 0.8

    # South & North edges
    count_x = int((2.0 * hw) / spacing)
    for i in range(count_x + 1):
        x = -hw + (2.0 * hw) * (i / count_x)
        add_post(x, -hd, 0.0, -1.0)
        add_post(x, hd, 0.0, 1.0)

    # West & East edges (skip corners already added)
    count_y = int((2.0 * hd) / spacing)
    for j in range(1, count_y):
        y = -hd + (2.0 * hd) * (j / count_y)
        add_post(-hw, y, -1.0, 0.0)
        add_post(hw, y, 1.0, 0.0)

    bm.to_mesh(post_mesh)
    bm.free()
    posts_obj = bpy.data.objects.new("Perimeter_Fence_Posts", post_mesh)
    posts_obj.data.materials.append(mat_galv_steel)
    link_to_collection(posts_obj, col)

    # Thin continuous rail ribbon representing the perimeter mesh fence panel
    panel_thickness = 0.05
    panel_z = fh * 0.5
    create_box("Fence_Panel_South", (2.0 * hw, panel_thickness, fh), (0.0, -hd, panel_z), mat_wire, col)
    create_box("Fence_Panel_North", (2.0 * hw, panel_thickness, fh), (0.0, hd, panel_z), mat_wire, col)
    create_box("Fence_Panel_West", (panel_thickness, 2.0 * hd, fh), (-hw, 0.0, panel_z), mat_wire, col)
    create_box("Fence_Panel_East", (panel_thickness, 2.0 * hd, fh), (hw, 0.0, panel_z), mat_wire, col)


def build_corner_markers(site, mat_orange, col):
    """High-visibility aviation boundary bollards at the four site corners."""
    hw = site["width_x"] / 2.0 - site["fence_margin"] + 1.5
    hd = site["depth_y"] / 2.0 - site["fence_margin"] + 1.5
    corners = [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]
    for idx, (cx, cy) in enumerate(corners, start=1):
        create_box(f"Boundary_Marker_{idx:02d}", (0.8, 0.8, 1.4), (cx, cy, 0.7), mat_orange, col)


def build_section_01():
    specs = load_specs()
    site = specs["zones"]["site"]
    col = get_or_create_collection(COLLECTION_NAME)

    # Materials (clean matte real-world albedo values)
    mat_grass = make_pbr_material("Mat_Airfield_Grass", (0.16, 0.28, 0.11), roughness=0.92)
    mat_asphalt = make_pbr_material("Mat_ServiceRoad_Asphalt", (0.09, 0.09, 0.10), roughness=0.82)
    mat_concrete = make_pbr_material("Mat_Drainage_Concrete", (0.45, 0.44, 0.41), roughness=0.88)
    mat_galv = make_pbr_material("Mat_Galvanized_Steel", (0.58, 0.60, 0.62), roughness=0.38, metallic=0.85)
    mat_wire = make_pbr_material("Mat_Fence_Mesh", (0.38, 0.40, 0.42), roughness=0.55, metallic=0.65)
    mat_orange = make_pbr_material("Mat_Aviation_Orange", (0.90, 0.30, 0.04), roughness=0.45)

    # 1. Main flat terrain pad (top face sits at Z = 0.0)
    pad_thickness = 0.4
    create_box(
        "Site_Terrain_Pad",
        (site["width_x"], site["depth_y"], pad_thickness),
        (0.0, 0.0, -pad_thickness / 2.0),
        mat_grass,
        col,
    )

    # 2. Perimeter service road loop
    build_perimeter_road(site, mat_asphalt, col)

    # 3. Drainage channels along airside infield
    build_drainage_ditches(site, mat_concrete, col)

    # 4. Perimeter security fence & posts
    build_perimeter_fence(site, mat_galv, mat_wire, col)

    # 5. Corner boundary markers
    build_corner_markers(site, mat_orange, col)

    print(f"[OK] Built {COLLECTION_NAME} ({len(col.objects)} objects).")


if __name__ == "__main__":
    build_section_01()

    if "--save" in sys.argv:
        idx = sys.argv.index("--save")
        out_name = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else "airport_01_site.blend"
        out_path = os.path.join(SCRIPT_DIR, out_name)
        bpy.ops.wm.save_as_mainfile(filepath=out_path)
        print(f"[OK] Saved: {out_path}")
