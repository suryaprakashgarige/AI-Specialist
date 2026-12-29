"""
build_world_colliders.py — Extract exact solid 3D obstacle AABBs and terrain
heightfields directly from Modern_Airport_v2.glb and Intl_Hub_v1.glb.

Two-tier precision:
  - Compound props (poles, vehicles, bollards, signs, PBB parts, ULDs):
    Split into individual connected triangle islands via Union-Find on quantized vertices.
  - Large concave/hollow/thin structures (hangar shell, terminal, parking garage,
    perimeter fence, viaduct, cargo warehouse, ATC tower, skybridge):
    Voxel-rasterized triangle surfaces merged into minimal tight boxes so open
    hangar doors, runway interiors, and viaduct underpasses STAY OPEN while every
    wall, pillar, fence line, and roof slab is physically solid!

Outputs:
  shared/world_colliders/{airport_id}.json
  sync_pilot_v1/public/world_colliders/{airport_id}.json
"""
from __future__ import annotations

import json
import math
import shutil
import struct
from pathlib import Path
from typing import Any

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[1]
OUT_SHARED = ROOT / "shared" / "world_colliders"
OUT_WEB = ROOT / "sync_pilot_v1" / "public" / "world_colliders"

AIRPORT_GLBS = {
    "modern_airport_v2": {
        "glb": ROOT / "sync_pilot_godot" / "assets" / "Modern_Airport_v2.glb",
        "pad_half_x": 585.0,
        "pad_z_min": -295.0,
        "pad_z_max": 295.0,
        "skirt_y_offset": 0.0,
    },
    "intl_hub_v1": {
        "glb": ROOT / "sync_pilot_godot" / "assets" / "Intl_Hub_v1.glb",
        "pad_half_x": 1685.0,
        "pad_z_min": -395.0,
        "pad_z_max": 395.0,
        "skirt_y_offset": 0.0,
    },
}

# Flat ground/painted markings/glass overlays/placeholders hidden by Godot WorldEnhancer
SKIP_EXACT_OR_PREFIX = (
    "Runway_09_27_Surface",
    "Runway_BlastPad_Chevrons",
    "Runway_ICAO_Markings_White",
    "Runway_Numeral_",
    "Runway_Shoulders_BlastPads",
    "Runway_SkidZone_",
    "Taxiway_Markings_Yellow",
    "Taxiway_Network_Asphalt",
    "Taxiway_Shoulders",
    "Apron_Concrete_Slabs",
    "Apron_GSERoad_Markings_White",
    "Apron_Gate_Stencil_",
    "Apron_Markings_Yellow",
    "Apron_Safety_Boxes_Red",
    "Apron_Stand_OilStain_",
    "Airside_Drainage_",
    "Drainage_Gravel_Verges",
    "ServiceRoad_Gravel_Shoulders",
    "Perimeter_Road_Markings",
    "Perimeter_Service_Road",
    "Landside_Road_Markings",
    "Landside_Viaduct_Roadways",
    "Surroundings_Access_Highways",
    "Surroundings_Highway_Markings",
    "Surroundings_Terrain_Skirt",
    "Site_Terrain_Pad",
    "Hangar_Interior_Floor",
    # Low-poly placeholder trees hidden by Godot WorldEnhancer (replaced by exact MultiMesh tree export)
    "Surroundings_Trees_",
    "Landside_Trees_",
    # Emissive-only LED strips / interior lighting / glass panes without structural mass
    "Lights_Runway_",
    "Lights_Taxiway_",
    "Lights_Threshold_",
    "Lights_ALSF_",
    "Lights_ILS_",
    "Terminal_Interior_Lighting",
    "Hangar_Bay_Lights",
    "ATC_Cab_Interior_Light",
    "ATC_Obstruction_Beacons",
    "ATC_Radar_Display_Screens",
    "Apron_FloodMast_Beacons",
    "Apron_FloodMast_LEDs",
    "Apron_VDGS_LED_Displays",
    "Boundary_Corner_Beacons",
    "GSE_Fleet_Beacons",
    "Landside_Streetlight_LEDs",
    "GSE_Safety_Cones_Orange",
    # Frangible runway/taxiway edge lights & signs
    "Airfield_Light_And_Sign_Housings",
    "Sign_",
)

# Large concave / hollow / perimeter structures -> voxel surface boxes (keeps doorways & interiors hollow!)
VOXEL_PREFIXES = (
    ("Perimeter_Fence_", 1.8, 0.9),
    ("Hangar_Corrugated_Shell", 2.0, 2.0),
    ("Hangar_Interior_Trusses_Tracks", 2.0, 2.0),
    ("Hangar_Sliding_Doors", 2.0, 2.0),
    ("Hangar_Clerestory_Glass", 2.0, 2.0),
    ("Cargo_Warehouse_Corrugated", 2.5, 2.5),
    ("Cargo_Canopy_Docks_Racks", 2.5, 2.5),
    ("Cargo_RollUp_Shutters", 2.0, 2.0),
    ("Terminal_Wave_Roof_Shell", 3.0, 2.5),
    ("Terminal_Floors_And_EndCores", 3.0, 2.5),
    ("Terminal_CurtainWall_", 2.5, 2.5),
    ("Terminal_Steel_Structure_", 2.5, 2.5),
    ("Terminal_Overhang_Soffits", 3.0, 2.0),
    ("Terminal_Roof_HVAC_", 2.5, 2.0),
    ("Terminal_Skylight_", 2.5, 2.0),
    ("Parking_Garage_And_Skybridge_Concrete", 3.0, 2.5),
    ("Parking_Roof_SolarCanopies", 3.0, 2.5),
    ("Parking_Steel_And_SolarFrames", 3.0, 2.5),
    ("Skybridge_Curtain_Glass", 2.5, 2.5),
    ("Landside_Viaduct_Concrete", 3.5, 2.5),
    ("Landside_ExpansionJoints_Shelters", 2.5, 2.5),
    ("Landside_Guardrails_Poles_Gantries", 2.5, 2.5),
    ("ATC_Tower_", 2.0, 2.0),
    ("ATC_Cab_Canted_Glass", 2.0, 2.0),
    ("Hub_ARFF_Red", 2.5, 2.0),
    ("Hub_Infra_", 2.5, 2.0),
    ("Hub_ILS_And_Infra_Concrete", 2.5, 2.0),
)

# Minimum height (m) for connected-component props to avoid tiny flush curbs/plates
MIN_PROP_HEIGHT_M = 0.85


def _should_skip(name: str) -> bool:
    for p in SKIP_EXACT_OR_PREFIX:
        if name == p or name.startswith(p):
            return True
    return False


def _voxel_cfg(name: str) -> tuple[float, float] | None:
    for pref, xz_step, y_step in VOXEL_PREFIXES:
        if name.startswith(pref):
            return (xz_step, y_step)
    return None


def _classify(name: str) -> tuple[str, str]:
    n = name
    if n.startswith("Perimeter_Fence_") or n.startswith("Perimeter_Security_"):
        return "fence", "Perimeter Fence"
    if n.startswith("ATC_"):
        return "tower", "ATC Tower"
    if n.startswith("Terminal_"):
        return "building", "Main Terminal"
    if n.startswith("Hangar_"):
        return "hangar", "Maintenance Hangar"
    if n.startswith("Cargo_Warehouse") or n.startswith("Cargo_RollUp") or n.startswith("Cargo_Canopy") or n.startswith("Cargo_Dock"):
        return "building", "Cargo Warehouse"
    if n.startswith("Cargo_ULD"):
        return "prop", "Cargo Container"
    if n.startswith("Parking_"):
        return "building", "Parking Garage"
    if n.startswith("Skybridge_"):
        return "bridge", "Skybridge"
    if n.startswith("Landside_Viaduct"):
        return "bridge", "Terminal Viaduct"
    if n.startswith("Landside_Gantry") or n.startswith("Landside_Guardrails"):
        return "pole", "Road Gantry / Pole"
    if n.startswith("Landside_Expansion") or n.startswith("Landside_BusShelter"):
        return "building", "Landside Shelter"
    if n.startswith("Landside_Vehicles"):
        return "vehicle", "Road Vehicle"
    if n.startswith("GSE_Fleet"):
        return "vehicle", "Ground Support Vehicle"
    if n.startswith("PBB_"):
        return "jetbridge", "Passenger Boarding Bridge"
    if n.startswith("Apron_FloodMast"):
        return "pole", "Apron Floodlight Mast"
    if n.startswith("Apron_Hydrants_And_VDGS"):
        return "pole", "VDGS Stanchion"
    if n.startswith("Hub_ARFF"):
        return "building", "ARFF Fire Station"
    if n.startswith("Hub_ILS") or n.startswith("Hub_Infra"):
        return "infra", "ILS / Airport Infrastructure"
    if n.startswith("Windsock"):
        return "pole", "Windsock Mast"
    if n.startswith("Boundary_Bollard") or n.startswith("Cargo_Safety_Bollards"):
        return "bollard", "Safety Bollard"
    if n.startswith("Airfield_Fixtures"):
        return "infra", "Airfield Structure"
    return "structure", name.replace("_", " ")


def _load_glb(path: Path) -> tuple[dict[str, Any], bytes]:
    data = path.read_bytes()
    magic, ver, _ = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and ver == 2
    jlen, jtype = struct.unpack_from("<II", data, 12)
    assert jtype == 0x4E4F534A
    gltf = json.loads(data[20 : 20 + jlen].decode("utf-8"))
    blen, btype = struct.unpack_from("<II", data, 20 + jlen)
    assert btype == 0x004E4942
    blob = data[28 + jlen : 28 + jlen + blen]
    return gltf, blob


_COMP_MAP = {
    5120: (np.int8, 1),
    5121: (np.uint8, 1),
    5122: (np.int16, 2),
    5123: (np.uint16, 2),
    5125: (np.uint32, 4),
    5126: (np.float32, 4),
}
_TYPE_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def _read_accessor(gltf: dict, blob: bytes, acc_idx: int) -> np.ndarray:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    dtype, item_sz = _COMP_MAP[acc["componentType"]]
    ncomp = _TYPE_COUNT[acc["type"]]
    count = acc["count"]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 0)
    elem_sz = item_sz * ncomp
    if stride == 0 or stride == elem_sz:
        arr = np.frombuffer(blob, dtype=dtype, count=count * ncomp, offset=offset)
        return arr.reshape((count, ncomp)) if ncomp > 1 else arr
    raw = np.frombuffer(blob, dtype=np.uint8, count=count * stride, offset=offset).reshape((count, stride))
    packed = raw[:, :elem_sz].copy().view(dtype)
    return packed.reshape((count, ncomp)) if ncomp > 1 else packed


def _node_mat(n: dict) -> np.ndarray:
    if "matrix" in n:
        return np.array(n["matrix"], dtype=np.float64).reshape((4, 4), order="F")
    t = n.get("translation", [0.0, 0.0, 0.0])
    x, y, z, w = n.get("rotation", [0.0, 0.0, 0.0, 1.0])
    s = n.get("scale", [1.0, 1.0, 1.0])
    rot = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
    ], dtype=np.float64)
    m = np.eye(4, dtype=np.float64)
    m[:3, :3] = rot * np.array(s, dtype=np.float64)[None, :]
    m[:3, 3] = t
    return m


def _extract_mesh_world_tris(gltf: dict, blob: bytes, node_idx: int, wm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mesh = gltf["meshes"][gltf["nodes"][node_idx]["mesh"]]
    all_v = []
    all_f = []
    v_off = 0
    for pr in mesh.get("primitives", []):
        pi = pr.get("attributes", {}).get("POSITION")
        if pi is None:
            continue
        v = _read_accessor(gltf, blob, pi).astype(np.float64)
        vw = (v @ wm[:3, :3].T) + wm[:3, 3]
        idx_i = pr.get("indices")
        if idx_i is not None:
            idx = _read_accessor(gltf, blob, idx_i).astype(np.int32).reshape(-1)
            f = idx[: (len(idx) // 3) * 3].reshape(-1, 3) + v_off
        else:
            f = np.arange((len(v) // 3) * 3, dtype=np.int32).reshape(-1, 3) + v_off
        all_v.append(vw)
        all_f.append(f)
        v_off += len(vw)
    if not all_v:
        return np.zeros((0, 3), dtype=np.float64), np.zeros((0, 3), dtype=np.int32)
    return np.vstack(all_v), np.vstack(all_f)


def _greedy_merge_voxels(occ: set[tuple[int, int, int]]) -> list[tuple[int, int, int, int, int, int]]:
    """Merge integer voxel coords (ix, iy, iz) into minimal non-overlapping axis-aligned boxes."""
    remaining = set(occ)
    boxes: list[tuple[int, int, int, int, int, int]] = []
    while remaining:
        seed = min(remaining)
        x0, y0, z0 = seed
        x1 = x0
        while (x1 + 1, y0, z0) in remaining:
            x1 += 1
        z1 = z0
        while all((x, y0, z1 + 1) in remaining for x in range(x0, x1 + 1)):
            z1 += 1
        y1 = y0
        while all((x, y1 + 1, z) in remaining for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)):
            y1 += 1
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                for z in range(z0, z1 + 1):
                    remaining.remove((x, y, z))
        boxes.append((x0, y0, z0, x1 + 1, y1 + 1, z1 + 1))
    return boxes


def _voxelize_triangles(verts: np.ndarray, faces: np.ndarray, xz_step: float, y_step: float, max_y_keep: float = 120.0) -> list[list[float]]:
    """Rasterize triangle surfaces densely onto a 3D grid, then greedily merge into tight AABBs."""
    if len(faces) == 0:
        return []
    # Vectorized surface point sampling: always include vertices + edge midpoints + centroid + sub-grid for large tris
    v0 = verts[faces[:, 0]]
    v1 = verts[faces[:, 1]]
    v2 = verts[faces[:, 2]]
    pts_list = [v0, v1, v2, (v0 + v1 + v2) / 3.0]

    # Subdivide large triangles so thin walls/roofs leave ZERO gaps between vertices
    e01 = np.linalg.norm(v1 - v0, axis=1)
    e12 = np.linalg.norm(v2 - v1, axis=1)
    e20 = np.linalg.norm(v0 - v2, axis=1)
    max_edge = np.maximum(np.maximum(e01, e12), e20)
    cell_min = min(xz_step, y_step)
    big_mask = max_edge > (cell_min * 0.85)
    if np.any(big_mask):
        bv0, bv1, bv2 = v0[big_mask], v1[big_mask], v2[big_mask]
        bmax = max_edge[big_mask]
        for k_idx in range(len(bv0)):
            n = int(min(48, math.ceil(bmax[k_idx] / (cell_min * 0.75))))
            if n <= 1:
                continue
            us = np.linspace(0.0, 1.0, n + 1)
            tri_pts = []
            p0, p1, p2 = bv0[k_idx], bv1[k_idx], bv2[k_idx]
            d1, d2 = p1 - p0, p2 - p0
            # Sample barycentric grid
            for i in range(n + 1):
                u = us[i]
                max_j = n - i
                if max_j == 0:
                    tri_pts.append(p0 + u * d1)
                else:
                    vs = np.linspace(0.0, 1.0 - u, max_j + 1)
                    tri_pts.append(p0[None, :] + u * d1[None, :] + vs[:, None] * d2[None, :])
            pts_list.append(np.vstack(tri_pts) if len(tri_pts) > 1 else np.atleast_2d(tri_pts[0]))

    pts = np.vstack(pts_list)
    # Ignore sub-grade footings/flush pads (keep anything >= 0.45 m above y=0)
    pts = pts[(pts[:, 1] >= 0.35) & (pts[:, 1] <= max_y_keep)]
    if len(pts) == 0:
        return []

    ix = np.floor(pts[:, 0] / xz_step).astype(np.int32)
    iy = np.floor(pts[:, 1] / y_step).astype(np.int32)
    iz = np.floor(pts[:, 2] / xz_step).astype(np.int32)
    # Deduplicate using numpy unique rows
    vox = np.unique(np.stack([ix, iy, iz], axis=1), axis=0)
    occ = {(int(r[0]), int(r[1]), int(r[2])) for r in vox}
    merged = _greedy_merge_voxels(occ)
    # Track tight min/max inside each box? Voxel step is already <= 2-3 m; keep exact voxel AABBs so zero gaps exist
    out = []
    for x0, y0, z0, x1, y1, z1 in merged:
        out.append([
            round(x0 * xz_step, 2),
            round(max(0.0, y0 * y_step), 2),
            round(z0 * xz_step, 2),
            round(x1 * xz_step, 2),
            round(y1 * y_step, 2),
            round(z1 * xz_step, 2),
        ])
    return out


def _split_connected_aabbs(verts: np.ndarray, faces: np.ndarray, quant_m: float = 0.08, min_h: float = MIN_PROP_HEIGHT_M) -> list[list[float]]:
    """Split a compound mesh into tight AABBs per spatially connected vertex island."""
    if len(verts) == 0 or len(faces) == 0:
        return []
    # Quantize vertex coordinates to weld coincident split-normal UV vertices
    q = np.round(verts / quant_m).astype(np.int64)
    _, inv = np.unique(q, axis=0, return_inverse=True)
    n_q = int(inv.max()) + 1
    fi = inv[faces]
    u = np.concatenate([fi[:, 0], fi[:, 1], fi[:, 2]])
    v = np.concatenate([fi[:, 1], fi[:, 2], fi[:, 0]])
    data = np.ones(len(u), dtype=np.int8)
    adj = csr_matrix((data, (u, v)), shape=(n_q, n_q))
    n_comp, labels = connected_components(adj, directed=False)
    v_labels = labels[inv]

    # Collect per-component min/max using vectorized scatter
    mn = np.full((n_comp, 3), np.inf, dtype=np.float64)
    mx = np.full((n_comp, 3), -np.inf, dtype=np.float64)
    np.minimum.at(mn, v_labels, verts)
    np.maximum.at(mx, v_labels, verts)

    out = []
    for c in range(n_comp):
        h = mx[c, 1] - mn[c, 1]
        if h < min_h or mx[c, 1] < 0.70:
            continue
        sx = mx[c, 0] - mn[c, 0]
        sz = mx[c, 2] - mn[c, 2]
        if sx < 0.05 and sz < 0.05:
            continue
        out.append([
            round(float(mn[c, 0]), 2),
            round(max(0.0, float(mn[c, 1])), 2),
            round(float(mn[c, 2]), 2),
            round(float(mx[c, 0]), 2),
            round(float(mx[c, 1]), 2),
            round(float(mx[c, 2]), 2),
        ])
    return out


def _sample_terrain_grid(verts: np.ndarray, grid_n: int = 129) -> dict[str, Any]:
    """Sample Surroundings_Terrain_Skirt max vertex elevation onto a regular XZ grid."""
    if len(verts) == 0:
        return {"xMin": -1000, "xMax": 1000, "zMin": -1000, "zMax": 1000, "n": 2, "heights": [0.0, 0.0, 0.0, 0.0]}
    xmin, zmin = float(verts[:, 0].min()), float(verts[:, 2].min())
    xmax, zmax = float(verts[:, 0].max()), float(verts[:, 2].max())
    dx = max(xmax - xmin, 1.0)
    dz = max(zmax - zmin, 1.0)
    cell_max = np.full((grid_n, grid_n), -1e9, dtype=np.float64)
    ix = np.clip(np.round((verts[:, 0] - xmin) / dx * (grid_n - 1)).astype(np.int32), 0, grid_n - 1)
    iz = np.clip(np.round((verts[:, 2] - zmin) / dz * (grid_n - 1)).astype(np.int32), 0, grid_n - 1)
    np.maximum.at(cell_max, (iz, ix), verts[:, 1])

    # Fill empty cells cleanly by bilinear/nearest propagation along Z then X
    valid = cell_max > -1e8
    cell_max[~valid] = 0.0
    for r in range(grid_n):
        idx = np.where(valid[r])[0]
        if len(idx) == 0:
            continue
        if len(idx) < grid_n:
            cell_max[r] = np.interp(np.arange(grid_n), idx, cell_max[r, idx])
            valid[r] = True
    for c in range(grid_n):
        idx = np.where(valid[:, c])[0]
        if len(idx) == 0:
            continue
        if len(idx) < grid_n:
            cell_max[:, c] = np.interp(np.arange(grid_n), idx, cell_max[idx, c])
    # Clamp sub-runway dips to 0.0 so ground reaction stays clean
    cell_max = np.maximum(0.0, cell_max)
    return {
        "xMin": round(xmin, 1),
        "xMax": round(xmax, 1),
        "zMin": round(zmin, 1),
        "zMax": round(zmax, 1),
        "n": grid_n,
        "heights": [round(float(v), 2) for v in cell_max.ravel()],
    }


def _merge_nearby_same_source(boxes: list[list[float]], name: str, cat: str, label: str) -> list[dict[str, Any]]:
    # Keep boxes as compact list tuples: [x0, y0, z0, x1, y1, z1, name_idx]
    return [{"b": b, "n": name, "c": cat, "l": label} for b in boxes]


def build_airport(airport_id: str, cfg: dict[str, Any]) -> None:
    glb_path = cfg["glb"]
    print(f"\n=== Extracting colliders for {airport_id} ({glb_path.name}) ===")
    gltf, blob = _load_glb(glb_path)
    nodes = gltf.get("nodes", [])
    parent: dict[int, int] = {}
    for i, n in enumerate(nodes):
        for ch in n.get("children", []):
            parent[ch] = i
    cache: dict[int, np.ndarray] = {}

    def world_mat(i: int) -> np.ndarray:
        if i in cache:
            return cache[i]
        m = _node_mat(nodes[i])
        if i in parent:
            m = world_mat(parent[i]) @ m
        cache[i] = m
        return m

    raw_items: list[dict[str, Any]] = []
    terrain = None
    cat_counts: dict[str, int] = {}

    for i, n in enumerate(nodes):
        if "mesh" not in n:
            continue
        name = n.get("name", f"node_{i}")
        if name == "Surroundings_Terrain_Skirt":
            v, _ = _extract_mesh_world_tris(gltf, blob, i, world_mat(i))
            terrain = _sample_terrain_grid(v, grid_n=129)
            print(f"  [TERRAIN] skirt x=[{terrain['xMin']},{terrain['xMax']}] z=[{terrain['zMin']},{terrain['zMax']}] max_y={max(terrain['heights']):.2f} m")
            continue
        if _should_skip(name):
            continue

        v, f = _extract_mesh_world_tris(gltf, blob, i, world_mat(i))
        if len(v) == 0 or len(f) == 0:
            continue
        if float(v[:, 1].max()) < 0.70:
            continue

        cat, label = _classify(name)
        vcfg = _voxel_cfg(name)
        if vcfg is not None:
            xz_step, y_step = vcfg
            boxes = _voxelize_triangles(v, f, xz_step=xz_step, y_step=y_step)
            mode = f"voxel({xz_step},{y_step})"
        else:
            boxes = _split_connected_aabbs(v, f, quant_m=0.08, min_h=MIN_PROP_HEIGHT_M)
            mode = "islands"

        # Drop tiny isolated fragments? No, keep solid poles/bollards too
        if boxes:
            cat_counts[cat] = cat_counts.get(cat, 0) + len(boxes)
            print(f"  {name:44s} [{mode:14s}] -> {len(boxes):4d} boxes ({cat})")
            raw_items.extend(_merge_nearby_same_source(boxes, name, cat, label))

    # Deduplicate/compact palette: boxes = [x0, y0, z0, x1, y1, z1, label_idx]
    palette: list[list[str]] = []
    pal_map: dict[tuple[str, str], int] = {}
    compact_boxes: list[list[Any]] = []
    for it in raw_items:
        key = (it["c"], it["l"])
        if key not in pal_map:
            pal_map[key] = len(palette)
            palette.append([it["c"], it["l"]])
        b = it["b"]
        compact_boxes.append([b[0], b[1], b[2], b[3], b[4], b[5], pal_map[key]])

    payload = {
        "airportId": airport_id,
        "version": 1,
        "pad": {
            "halfX": cfg["pad_half_x"],
            "zMin": cfg["pad_z_min"],
            "zMax": cfg["pad_z_max"],
        },
        "palette": palette,
        "boxes": compact_boxes,
        "terrain": terrain,
    }

    OUT_SHARED.mkdir(parents=True, exist_ok=True)
    OUT_WEB.mkdir(parents=True, exist_ok=True)
    out_p = OUT_SHARED / f"{airport_id}.json"
    out_p.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    shutil.copy2(out_p, OUT_WEB / f"{airport_id}.json")
    sz_kb = out_p.stat().st_size / 1024.0
    print(f"[DONE] {airport_id}: {len(compact_boxes)} solid boxes, {sz_kb:.1f} KB, categories={cat_counts}")


def main() -> None:
    for aid, cfg in AIRPORT_GLBS.items():
        build_airport(aid, cfg)


if __name__ == "__main__":
    main()
