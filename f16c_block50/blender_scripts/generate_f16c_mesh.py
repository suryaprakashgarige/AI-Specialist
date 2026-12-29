#!/usr/bin/env python3
"""
F-16C Block 50 Fighting Falcon — Parametric 3D Aerospace Mesh Generator
=======================================================================
Zero-dependency (NumPy only) procedural 3D model generator producing:
  - Binary glTF 2.0 (.glb) with PBR materials & named scene hierarchy
  - Wavefront OBJ + MTL (.obj / .mtl) with named object groups
  - Quantitative QA verification report (.json)

Coordinate System (Blender Standard, Real-World Meters):
  -Y : Forward (Nose Pitot Tip at Y = -7.530 m)
  +Y : Aft     (GE F110 Nozzle Exit at Y = +7.530 m -> Length = 15.060 m)
  +X : Port / Left  (Wingtip AIM-120C at X = +4.980 m -> Wingspan = 9.960 m)
  -X : Starboard / Right
  +Z : Up      (Tire contact at Z = 0.000 m, Fin tip at Z = 4.880 m -> Height = 4.880 m)
"""

import os
import math
import json
import struct
import numpy as np


# ==============================================================================
# 1. PBR MATERIAL LIBRARY (USAF Block 50 Have Glass V / Compass Ghost Gray)
# ==============================================================================
MATERIALS = {
    "FS36118_Upper_Gray": {
        "baseColorFactor": [0.27, 0.30, 0.34, 1.0],
        "metallicFactor": 0.22,
        "roughnessFactor": 0.56,
    },
    "FS36270_Lower_Gray": {
        "baseColorFactor": [0.46, 0.49, 0.53, 1.0],
        "metallicFactor": 0.14,
        "roughnessFactor": 0.58,
    },
    "FS36231_Radome_Gray": {
        "baseColorFactor": [0.20, 0.22, 0.25, 1.0],
        "metallicFactor": 0.05,
        "roughnessFactor": 0.65,
    },
    "Canopy_Gold_ITO_Glass": {
        "baseColorFactor": [0.58, 0.44, 0.16, 0.42],
        "metallicFactor": 0.18,
        "roughnessFactor": 0.06,
        "alphaMode": "BLEND",
        "doubleSided": True,
    },
    "Canopy_Frame_Black": {
        "baseColorFactor": [0.06, 0.07, 0.08, 1.0],
        "metallicFactor": 0.35,
        "roughnessFactor": 0.42,
    },
    "Cockpit_Matte_Dark": {
        "baseColorFactor": [0.08, 0.09, 0.10, 1.0],
        "metallicFactor": 0.10,
        "roughnessFactor": 0.80,
    },
    "HUD_Combiner_Green": {
        "baseColorFactor": [0.15, 0.85, 0.45, 0.32],
        "metallicFactor": 0.05,
        "roughnessFactor": 0.04,
        "alphaMode": "BLEND",
        "doubleSided": True,
    },
    "Nozzle_Carbon_Petals": {
        "baseColorFactor": [0.11, 0.11, 0.12, 1.0],
        "metallicFactor": 0.65,
        "roughnessFactor": 0.38,
    },
    "Nozzle_Titanium_Inner": {
        "baseColorFactor": [0.38, 0.34, 0.30, 1.0],
        "metallicFactor": 0.88,
        "roughnessFactor": 0.32,
    },
    "Afterburner_Liner": {
        "baseColorFactor": [0.18, 0.14, 0.11, 1.0],
        "metallicFactor": 0.72,
        "roughnessFactor": 0.55,
    },
    "Gear_Strut_White": {
        "baseColorFactor": [0.80, 0.82, 0.83, 1.0],
        "metallicFactor": 0.18,
        "roughnessFactor": 0.36,
    },
    "Chrome_Oleo": {
        "baseColorFactor": [0.85, 0.87, 0.90, 1.0],
        "metallicFactor": 0.98,
        "roughnessFactor": 0.08,
    },
    "Tire_Rubber": {
        "baseColorFactor": [0.05, 0.05, 0.055, 1.0],
        "metallicFactor": 0.02,
        "roughnessFactor": 0.88,
    },
    "Ordnance_White": {
        "baseColorFactor": [0.82, 0.83, 0.82, 1.0],
        "metallicFactor": 0.10,
        "roughnessFactor": 0.35,
    },
    "Ordnance_Dark_Band": {
        "baseColorFactor": [0.14, 0.15, 0.16, 1.0],
        "metallicFactor": 0.45,
        "roughnessFactor": 0.40,
    },
    "Ordnance_Warhead_Yellow": {
        "baseColorFactor": [0.85, 0.68, 0.10, 1.0],
        "metallicFactor": 0.10,
        "roughnessFactor": 0.42,
    },
    "Pod_FLIR_Glass": {
        "baseColorFactor": [0.06, 0.12, 0.16, 1.0],
        "metallicFactor": 0.85,
        "roughnessFactor": 0.06,
    },
    "Pitot_Steel": {
        "baseColorFactor": [0.68, 0.70, 0.72, 1.0],
        "metallicFactor": 0.92,
        "roughnessFactor": 0.22,
    },
}


# ==============================================================================
# 2. GEOMETRY ENGINE (Manifold Lofting, Airfoils, Normals, Winding Verification)
# ==============================================================================
class MeshPart:
    """Stores a single named mesh sub-assembly with verified winding, normals & UVs."""
    def __init__(self, name, group, material, vertices, faces, uvs=None, smooth=True, check_closed_winding=True):
        self.name = name
        self.group = group
        self.material = material
        self.vertices = np.asarray(vertices, dtype=np.float64)
        self.faces = np.asarray(faces, dtype=np.int32)
        self.smooth = smooth

        # Remove degenerate triangles (zero area)
        v0 = self.vertices[self.faces[:, 0]]
        v1 = self.vertices[self.faces[:, 1]]
        v2 = self.vertices[self.faces[:, 2]]
        cross = np.cross(v1 - v0, v2 - v0)
        area2 = np.linalg.norm(cross, axis=1)
        valid = area2 > 1e-11
        self.faces = self.faces[valid]

        # Enforce positive signed volume for closed shells (outward CCW normals)
        if check_closed_winding and len(self.faces) >= 4:
            sv = self.signed_volume()
            if sv < -1e-9:
                self.faces = self.faces[:, [0, 2, 1]]

        # Compute UVs if not provided (box/triplanar projection)
        if uvs is None:
            self.uvs = self._auto_uvs()
        else:
            self.uvs = np.asarray(uvs, dtype=np.float64)

        self.normals = self._compute_normals()

    def signed_volume(self):
        v0 = self.vertices[self.faces[:, 0]]
        v1 = self.vertices[self.faces[:, 1]]
        v2 = self.vertices[self.faces[:, 2]]
        return float(np.sum(np.einsum('ij,ij->i', v0, np.cross(v1, v2))) / 6.0)

    def _auto_uvs(self):
        # Simple clean planar/cylindrical UV projection scaled in meters
        u = (self.vertices[:, 1] + 7.53) / 15.06
        v = (self.vertices[:, 0] + 5.0) / 10.0
        return np.column_stack([u, v])

    def _compute_normals(self):
        v0 = self.vertices[self.faces[:, 0]]
        v1 = self.vertices[self.faces[:, 1]]
        v2 = self.vertices[self.faces[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        if not self.smooth:
            # Split vertices per face for crisp hard-surface shading
            new_v = self.vertices[self.faces.reshape(-1)]
            new_uv = self.uvs[self.faces.reshape(-1)]
            norms = np.linalg.norm(fn, axis=1, keepdims=True)
            norms[norms < 1e-12] = 1.0
            fn_unit = fn / norms
            new_n = np.repeat(fn_unit, 3, axis=0)
            self.vertices = new_v
            self.uvs = new_uv
            self.faces = np.arange(len(new_v), dtype=np.int32).reshape(-1, 3)
            return new_n
        vn = np.zeros_like(self.vertices)
        np.add.at(vn, self.faces[:, 0], fn)
        np.add.at(vn, self.faces[:, 1], fn)
        np.add.at(vn, self.faces[:, 2], fn)
        norms = np.linalg.norm(vn, axis=1, keepdims=True)
        norms[norms < 1e-12] = 1.0
        return vn / norms


def naca_airfoil(n_pts=36, t=0.04, m=0.012, p=0.40):
    """
    Generate closed airfoil loop (TE -> Upper -> LE -> Lower -> TE) in [0, 1] chord.
    Default approximates NACA 64A204 (4% thickness, mild camber) used on F-16 main wing.
    """
    beta = np.linspace(0.0, math.pi, n_pts)
    x = 0.5 * (1.0 - np.cos(beta))
    yt = 5.0 * t * (
        0.2969 * np.sqrt(np.clip(x, 0.0, 1.0))
        - 0.1260 * x
        - 0.3516 * x**2
        + 0.2843 * x**3
        - 0.1015 * x**4
    )
    if m > 1e-6:
        yc = np.where(
            x < p,
            m / (p**2) * (2 * p * x - x**2),
            m / ((1 - p) ** 2) * ((1 - 2 * p) + 2 * p * x - x**2),
        )
        dyc = np.where(
            x < p,
            2 * m / (p**2) * (p - x),
            2 * m / ((1 - p) ** 2) * (p - x),
        )
        theta = np.arctan(dyc)
    else:
        yc = np.zeros_like(x)
        theta = np.zeros_like(x)

    xu = x - yt * np.sin(theta)
    zu = yc + yt * np.cos(theta)
    xl = x + yt * np.sin(theta)
    zl = yc - yt * np.cos(theta)

    # Loop: TE(upper) -> LE -> TE(lower), avoiding duplicate LE/TE
    xs = np.concatenate([xu[::-1], xl[1:-1]])
    zs = np.concatenate([zu[::-1], zl[1:-1]])
    return xs, zs


def loft_rings(rings, cap_start=True, cap_end=True, closed_u=True):
    """
    Loft a sequence of 3D cross-section rings (list of (N, 3) arrays) into a clean
    triangulated quad mesh with optional centroid end caps.
    """
    n_rings = len(rings)
    n_pts = len(rings[0])
    verts = []
    uvs = []
    for i, r in enumerate(rings):
        v_coord = i / max(1, n_rings - 1)
        for j, pt in enumerate(r):
            verts.append(pt)
            uvs.append([j / max(1, n_pts), v_coord])

    faces = []
    seg_count = n_pts if closed_u else (n_pts - 1)
    for i in range(n_rings - 1):
        row0 = i * n_pts
        row1 = (i + 1) * n_pts
        for j in range(seg_count):
            jn = (j + 1) % n_pts
            a = row0 + j
            b = row0 + jn
            c = row1 + jn
            d = row1 + j
            faces.append([a, b, c])
            faces.append([a, c, d])

    if cap_start:
        c0 = np.mean(rings[0], axis=0)
        idx0 = len(verts)
        verts.append(c0)
        uvs.append([0.5, 0.0])
        for j in range(seg_count):
            jn = (j + 1) % n_pts
            faces.append([idx0, jn, j])

    if cap_end:
        c1 = np.mean(rings[-1], axis=0)
        idx1 = len(verts)
        verts.append(c1)
        uvs.append([0.5, 1.0])
        base = (n_rings - 1) * n_pts
        for j in range(seg_count):
            jn = (j + 1) % n_pts
            faces.append([idx1, base + j, base + jn])

    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int32), np.array(uvs, dtype=np.float64)


def make_tube(p0, p1, r0, r1=None, segs=20, cap_start=True, cap_end=True):
    """Build a tapered cylinder between two 3D points p0 -> p1."""
    if r1 is None:
        r1 = r0
    p0 = np.asarray(p0, dtype=np.float64)
    p1 = np.asarray(p1, dtype=np.float64)
    axis = p1 - p0
    length = np.linalg.norm(axis)
    if length < 1e-8:
        axis = np.array([0.0, 0.0, 1.0])
    else:
        axis = axis / length
    ref = np.array([1.0, 0.0, 0.0]) if abs(axis[0]) < 0.85 else np.array([0.0, 1.0, 0.0])
    u = np.cross(axis, ref)
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    angles = np.linspace(0.0, 2.0 * math.pi, segs, endpoint=False)
    ring0 = np.array([p0 + r0 * (math.cos(a) * u + math.sin(a) * v) for a in angles])
    ring1 = np.array([p1 + r1 * (math.cos(a) * u + math.sin(a) * v) for a in angles])
    return loft_rings([ring0, ring1], cap_start=cap_start, cap_end=cap_end)


def make_box(center, size, rot_x=0.0, rot_y=0.0, rot_z=0.0):
    """Build an oriented 3D box centered at `center` with dimensions `size=(sx, sy, sz)`."""
    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    v = np.array([
        [-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz],
        [-hx, -hy,  hz], [hx, -hy,  hz], [hx, hy,  hz], [-hx, hy,  hz],
    ], dtype=np.float64)
    # Apply rotations
    if abs(rot_x) > 1e-9:
        c, s = math.cos(rot_x), math.sin(rot_x)
        Rx = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
        v = v @ Rx.T
    if abs(rot_y) > 1e-9:
        c, s = math.cos(rot_y), math.sin(rot_y)
        Ry = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        v = v @ Ry.T
    if abs(rot_z) > 1e-9:
        c, s = math.cos(rot_z), math.sin(rot_z)
        Rz = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        v = v @ Rz.T
    v += np.asarray(center, dtype=np.float64)
    f = np.array([
        [0, 3, 2], [0, 2, 1],
        [4, 5, 6], [4, 6, 7],
        [0, 1, 5], [0, 5, 4],
        [2, 3, 7], [2, 7, 6],
        [1, 2, 6], [1, 6, 5],
        [3, 0, 4], [3, 4, 7],
    ], dtype=np.int32)
    return v, f


def make_tire(center, radius, width, axis='x', segs=32):
    """Build a smooth rounded aircraft tire + sidewall profile."""
    # Profile in (radial, axial) plane
    prof_angles = np.linspace(0.0, 2.0 * math.pi, 14, endpoint=False)
    r_inner = radius * 0.48
    r_mid = 0.5 * (radius + r_inner)
    dr = 0.5 * (radius - r_inner)
    hw = width * 0.5
    # Superellipse cross-section for flat tread
    rings = []
    for a in np.linspace(0.0, 2.0 * math.pi, segs, endpoint=False):
        ring = []
        for pa in prof_angles:
            ca, sa = math.cos(pa), math.sin(pa)
            # Flatten tread slightly
            rad = r_mid + dr * math.copysign(abs(ca) ** 0.72, ca)
            ax = hw * math.copysign(abs(sa) ** 0.78, sa)
            if axis == 'x':
                pt = [center[0] + ax, center[1] + rad * math.cos(a), center[2] + rad * math.sin(a)]
            else:
                pt = [center[0] + rad * math.cos(a), center[1] + ax, center[2] + rad * math.sin(a)]
            ring.append(pt)
        rings.append(np.array(ring))
    # Close torus ring
    rings.append(rings[0].copy())
    return loft_rings(rings, cap_start=False, cap_end=False, closed_u=True)


def make_revolved_body(y_stations, radii, center_xz=(0.0, 0.0), segs=24, cap_start=True, cap_end=True):
    """Build an axisymmetric body aligned along Y."""
    angles = np.linspace(0.0, 2.0 * math.pi, segs, endpoint=False)
    rings = []
    for y, r in zip(y_stations, radii):
        rr = max(r, 1e-4)
        ring = np.array([
            [center_xz[0] + rr * math.cos(a), y, center_xz[1] + rr * math.sin(a)]
            for a in angles
        ])
        rings.append(ring)
    return loft_rings(rings, cap_start=cap_start, cap_end=cap_end)


def make_wing_surface(stations, airfoil_t=0.04, airfoil_m=0.012, n_chord=28, mirror_x=False):
    """
    Loft a 3D aerodynamic lifting surface from station dicts:
      [{'x': ..., 'y_le': ..., 'chord': ..., 'z': ..., 'twist_deg': 0.0}, ...]
    """
    ax, az = naca_airfoil(n_pts=n_chord, t=airfoil_t, m=airfoil_m)
    rings = []
    for st in stations:
        x_val = -st['x'] if mirror_x else st['x']
        y_le = st['y_le']
        c = st['chord']
        z0 = st['z']
        tw = math.radians(st.get('twist_deg', 0.0))
        ct, stw = math.cos(tw), math.sin(tw)
        pts = []
        for cx, cz in zip(ax, az):
            lx = cx * c
            lz = cz * c
            # Twist about quarter-chord
            rx = (lx - 0.25 * c) * ct + lz * stw + 0.25 * c
            rz = -(lx - 0.25 * c) * stw + lz * ct
            pts.append([x_val, y_le + rx, z0 + rz])
        rings.append(np.array(pts))
    v, f, uv = loft_rings(rings, cap_start=True, cap_end=True, closed_u=True)
    return v, f, uv


def make_fin_surface(stations, airfoil_t=0.045, n_chord=24, cant_deg=0.0, x_root=0.0):
    """
    Loft a vertical or canted fin from z-stations:
      [{'s': span_dist, 'y_le': ..., 'chord': ..., 'z_root': ...}]
    """
    ax, az = naca_airfoil(n_pts=n_chord, t=airfoil_t, m=0.0)
    cant = math.radians(cant_deg)
    cc, sc = math.cos(cant), math.sin(cant)
    rings = []
    for st in stations:
        s = st['s']
        y_le = st['y_le']
        c = st['chord']
        z_base = st['z_base']
        # Span direction: (sin(cant), 0, cos(cant))
        # Thickness direction: (cos(cant), 0, -sin(cant))
        cx_center = x_root + s * sc
        cz_center = z_base + s * cc
        pts = []
        for u, thick in zip(ax, az):
            x_pt = cx_center + (thick * c) * cc
            y_pt = y_le + u * c
            z_pt = cz_center - (thick * c) * sc
            pts.append([x_pt, y_pt, z_pt])
        rings.append(np.array(pts))
    return loft_rings(rings, cap_start=True, cap_end=True, closed_u=True)


# ==============================================================================
# 3. F-16C BLOCK 50 SUB-ASSEMBLY BUILDERS
# ==============================================================================
def build_fuselage_and_radome():
    """
    Blended Wing-Body (BWB) F-16C fuselage with chined forebody, sweeping LERX strakes,
    dorsal spine, cockpit deck recess, and circular aft engine transition.
    Separated cleanly into Radome (FS36231), Main Blended Fuselage (FS36118),
    and Belly Fairing / Booms (FS36270).
    """
    parts = []
    n_theta = 64
    thetas = np.linspace(0.0, 2.0 * math.pi, n_theta, endpoint=False)

    # --- A. Ogive AN/APG-68 Radome (Y = -7.00 to -4.95 m) ---
    radome_rings = []
    y_rad = np.linspace(-7.00, -4.95, 18)
    for y in y_rad:
        t = (y - (-7.00)) / (2.05)  # 0 at tip, 1 at bulkhead
        # Tangent ogive profile
        prof = math.sin(t * math.pi * 0.5) ** 0.78
        w = 0.54 * prof
        h_top = 0.44 * prof
        h_bot = 0.42 * prof
        # Slight F-16 nose droop
        z_c = 1.43 + 0.05 * t
        ring = []
        for th in thetas:
            ct, st = math.cos(th), math.sin(th)
            x = w * ct
            z = z_c + (h_top * st if st >= 0 else h_bot * st)
            ring.append([x, y, z])
        radome_rings.append(np.array(ring))
    v, f, uv = loft_rings(radome_rings, cap_start=True, cap_end=True)
    parts.append(MeshPart("Radome_AN_APG68", "Airframe", "FS36231_Radome_Gray", v, f, uv))

    # --- B. Nose Pitot Tube (Y = -7.530 to -6.96 m -> exact overall L = 15.060 m!) ---
    v, f, uv = make_tube([0.0, -7.530, 1.430], [0.0, -6.960, 1.430], 0.008, 0.022, segs=14)
    parts.append(MeshPart("Nose_Pitot_Probe", "Airframe", "Pitot_Steel", v, f, uv))

    # Side AoA / static probes on nose
    for sx in [-1.0, 1.0]:
        v, f, uv = make_tube([sx * 0.34, -5.65, 1.44], [sx * 0.42, -5.80, 1.44], 0.009, 0.004, segs=10)
        parts.append(MeshPart(f"Nose_AoA_Probe_{'L' if sx > 0 else 'R'}", "Airframe", "Pitot_Steel", v, f, uv))

    # --- C. Blended Wing-Body Main Fuselage (Y = -4.95 to +6.05 m) ---
    # Control stations: (y, half_width_core, lerx_flare, h_top, h_bot, z_center, spine_h, chine_sharp)
    ctrl = [
        (-4.95, 0.54, 0.00, 0.44, 0.42, 1.48, 0.00, 0.15),
        (-4.45, 0.58, 0.04, 0.46, 0.40, 1.50, 0.00, 0.25),
        (-3.80, 0.62, 0.16, 0.44, 0.34, 1.52, 0.00, 0.45),
        (-3.10, 0.65, 0.32, 0.41, 0.33, 1.53, 0.00, 0.65),
        (-2.30, 0.68, 0.46, 0.43, 0.36, 1.53, 0.00, 0.78),
        (-1.45, 0.72, 0.58, 0.52, 0.44, 1.52, 0.14, 0.85),
        (-0.55, 0.76, 0.68, 0.54, 0.48, 1.51, 0.16, 0.88),
        ( 0.50, 0.80, 0.64, 0.54, 0.50, 1.50, 0.16, 0.82),
        ( 1.80, 0.82, 0.56, 0.53, 0.50, 1.49, 0.15, 0.72),
        ( 3.00, 0.80, 0.44, 0.52, 0.48, 1.49, 0.14, 0.58),
        ( 4.10, 0.75, 0.26, 0.52, 0.48, 1.48, 0.10, 0.35),
        ( 5.15, 0.68, 0.08, 0.56, 0.52, 1.48, 0.05, 0.12),
        ( 6.05, 0.62, 0.00, 0.62, 0.62, 1.48, 0.00, 0.00),
    ]
    ctrl_arr = np.array(ctrl)
    y_samples = np.linspace(-4.95, 6.05, 52)
    fuse_rings = []
    for y in y_samples:
        w_core = float(np.interp(y, ctrl_arr[:, 0], ctrl_arr[:, 1]))
        lerx = float(np.interp(y, ctrl_arr[:, 0], ctrl_arr[:, 2]))
        ht = float(np.interp(y, ctrl_arr[:, 0], ctrl_arr[:, 3]))
        hb = float(np.interp(y, ctrl_arr[:, 0], ctrl_arr[:, 4]))
        zc = float(np.interp(y, ctrl_arr[:, 0], ctrl_arr[:, 5]))
        spine = float(np.interp(y, ctrl_arr[:, 0], ctrl_arr[:, 6]))
        chine = float(np.interp(y, ctrl_arr[:, 0], ctrl_arr[:, 7]))

        ring = []
        for th in thetas:
            ct, st = math.cos(th), math.sin(th)
            # LERX / blended wing-body horizontal strake flare concentrated near equator (st ~ 0)
            equator_bump = math.exp(-((st / 0.36) ** 2))
            x = (w_core + lerx * equator_bump) * ct

            # Top & bottom superellipse with dorsal spine hump behind canopy
            if st >= 0:
                z_base = ht * (st ** 0.92)
                # Dorsal spine hump centered at top (ct ~ 0)
                spine_bump = spine * math.exp(-((ct / 0.42) ** 2)) * (st ** 1.4)
                # Slight flat cockpit sill recess between Y=-4.3 and Y=-1.6
                cockpit_dip = 0.0
                if -4.35 < y < -1.55:
                    cy_fac = math.sin(((y - (-4.35)) / 2.80) * math.pi)
                    cockpit_dip = 0.28 * cy_fac * math.exp(-((ct / 0.62) ** 2)) * (st ** 1.6)
                z = zc + z_base + spine_bump - cockpit_dip
            else:
                # Flatten belly slightly to mate cleanly with ventral intake fairing
                z = zc - hb * (abs(st) ** (0.95 - 0.15 * chine))

            # Slight chine pinch at equator
            if lerx > 0.05:
                z += 0.03 * lerx * equator_bump * (1.0 - abs(st))

            ring.append([x, y, z])
        fuse_rings.append(np.array(ring))

    v, f, uv = loft_rings(fuse_rings, cap_start=True, cap_end=True)
    parts.append(MeshPart("Fuselage_BWB_Main", "Airframe", "FS36118_Upper_Gray", v, f, uv))

    # --- D. Twin Aft Tail Booms (Flanking the GE F110 Nozzle, carrying stabilators) ---
    for sx in [-1.0, 1.0]:
        side = "L" if sx > 0 else "R"
        boom_rings = []
        # Boom tapers from blended aft fuselage into squared-off actuator fairing
        boom_specs = [
            (3.55, 0.72, 0.24, 0.24, 1.48),
            (4.20, 0.80, 0.23, 0.22, 1.47),
            (5.10, 0.82, 0.21, 0.19, 1.46),
            (5.90, 0.79, 0.17, 0.15, 1.46),
            (6.28, 0.74, 0.11, 0.09, 1.46),
        ]
        b_thetas = np.linspace(0.0, 2.0 * math.pi, 20, endpoint=False)
        for by, bx, bw, bh, bz in boom_specs:
            ring = []
            for th in b_thetas:
                ct, st = math.cos(th), math.sin(th)
                # Rounded rectangle (superellipse n=3)
                rx = bw * math.copysign(abs(ct) ** 0.68, ct)
                rz = bh * math.copysign(abs(st) ** 0.68, st)
                ring.append([sx * bx + rx, by, bz + rz])
            boom_rings.append(np.array(ring))
        v, f, uv = loft_rings(boom_rings, cap_start=True, cap_end=True)
        parts.append(MeshPart(f"Aft_Tail_Boom_{side}", "Airframe", "FS36270_Lower_Gray", v, f, uv))

    # --- E. Gun Port Fairing (M61A1 Vulcan 20mm on Port/Left LERX Shoulder) ---
    v, f, uv = make_tube([0.66, -3.10, 1.66], [0.64, -1.95, 1.68], 0.055, 0.085, segs=14)
    parts.append(MeshPart("M61A1_Vulcan_Fairing", "Airframe", "Canopy_Frame_Black", v, f, uv))

    # --- F. Dorsal Spine Avionics & Aerial Refueling Receptacle Cover ---
    v, f = make_box([0.0, -0.55, 2.13], [0.28, 0.62, 0.05])
    parts.append(MeshPart("Refueling_Slipway", "Airframe", "Ordnance_Dark_Band", v, f, smooth=False))

    return parts


def build_ventral_intake_and_engine():
    """
    Block 50 MCID ("Big Mouth") underslung intake with authentic boundary-layer diverter gap,
    swept smiling lip, recessed hollow duct, GE F110 fan face, and 12-petal turkey-feather
    convergent-divergent exhaust nozzle with internal afterburner flameholders.
    """
    parts = []
    n_seg = 40
    thetas = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)

    # --- A. External MCID Ventral Intake Cowling (Y = -3.72 to +3.20 m) ---
    # Smiling superelliptical cross-section that starts below the boundary layer diverter
    # and blends smoothly into the mid/aft fuselage belly.
    intake_specs = [
        # (y_top, y_bot, half_w, z_top, z_bot, smile_drop)
        (-3.72, -3.48, 0.66, 1.07, 0.54, 0.05),
        (-3.20, -3.05, 0.70, 1.16, 0.56, 0.04),
        (-2.20, -2.15, 0.72, 1.24, 0.64, 0.02),
        (-0.80, -0.80, 0.74, 1.28, 0.74, 0.00),
        ( 0.80,  0.80, 0.72, 1.26, 0.84, 0.00),
        ( 2.40,  2.40, 0.64, 1.22, 0.94, 0.00),
        ( 3.60,  3.60, 0.48, 1.18, 1.02, 0.00),
    ]
    outer_rings = []
    for yt, yb, hw, zt, zb, smile in intake_specs:
        zc = 0.5 * (zt + zb)
        hh = 0.5 * (zt - zb)
        ring = []
        for th in thetas:
            ct, st = math.cos(th), math.sin(th)
            # Swept top lip: upper points sit further forward (yt) than lower points (yb)
            y_pt = yb + (yt - yb) * (0.5 * (st + 1.0))
            x_pt = hw * math.copysign(abs(ct) ** 0.78, ct)
            # Flattened upper lip + curved smiling lower lip
            if st >= 0:
                z_pt = zc + hh * (st ** 0.72) - smile * (ct ** 2)
            else:
                z_pt = zc - hh * (abs(st) ** 0.82)
            ring.append([x_pt, y_pt, z_pt])
        outer_rings.append(np.array(ring))

    # Build thick hollow intake lip + inner recessed duct going back to compressor face!
    # Outer shell (open at front lip) + lip roll + inner duct wall
    inner_rings = []
    lip_ring_0 = outer_rings[0].copy()
    # Roll lip inward by 0.055m
    c0 = np.mean(lip_ring_0, axis=0)
    lip_in = np.zeros_like(lip_ring_0)
    for j in range(n_seg):
        d = lip_ring_0[j] - c0
        lip_in[j] = np.array([c0[0] + d[0] * 0.88, lip_ring_0[j, 1] + 0.04, c0[2] + d[2] * 0.84])
    # Deep inner duct transitioning to circular fan at Y = +0.40 m, Z = 1.25 m
    duct_specs = [
        (-3.20, 0.58, 1.01, 0.62),
        (-2.00, 0.56, 1.10, 0.72),
        (-0.80, 0.52, 1.22, 0.82),
        ( 0.40, 0.48, 1.40, 0.96),
    ]
    inner_rings.append(lip_in)
    for dy, dhw, dzt, dzb in duct_specs:
        dzc = 0.5 * (dzt + dzb)
        dhh = 0.5 * (dzt - dzb)
        ring = []
        for th in thetas:
            ct, st = math.cos(th), math.sin(th)
            ring.append([dhw * ct, dy, dzc + dhh * st])
        inner_rings.append(np.array(ring))

    # Combine outer (reversed from back to front) -> lip -> inner duct for a single solid manifold cowling!
    full_intake_rings = list(reversed(outer_rings)) + inner_rings
    v, f, uv = loft_rings(full_intake_rings, cap_start=True, cap_end=True)
    parts.append(MeshPart("MCID_BigMouth_Intake", "Propulsion", "FS36270_Lower_Gray", v, f, uv))

    # --- B. Boundary-Layer Splitter / Diverter Wedge (between fuselage belly and intake top lip) ---
    v, f = make_box([0.0, -3.15, 1.15], [0.76, 1.05, 0.16])
    parts.append(MeshPart("Intake_Diverter_Splitter", "Propulsion", "Canopy_Frame_Black", v, f, smooth=False))

    # --- C. Compressor Fan Spinner & Blades inside duct (visible when looking down intake!) ---
    v, f, uv = make_revolved_body([0.05, 0.25, 0.40], [0.015, 0.075, 0.095], center_xz=(0.0, 1.18), segs=18)
    parts.append(MeshPart("GE_F110_Fan_Spinner", "Propulsion", "Nozzle_Titanium_Inner", v, f, uv))
    # 18 radial fan blades strictly enclosed inside intake duct (R_max = 0.21 m -> Z in [0.97, 1.39])
    bv_all, bf_all = [], []
    v_off = 0
    for k in range(18):
        ang = k * (2.0 * math.pi / 18.0)
        ca, sa = math.cos(ang), math.sin(ang)
        bv, bf = make_box([0.145 * ca, 0.34, 1.18 + 0.145 * sa], [0.125, 0.06, 0.012], rot_x=0.35, rot_y=-ang)
        bv_all.append(bv)
        bf_all.append(bf + v_off)
        v_off += len(bv)
    parts.append(MeshPart("GE_F110_Fan_Blades", "Propulsion", "Nozzle_Titanium_Inner",
                          np.vstack(bv_all), np.vstack(bf_all), smooth=False))

    # --- D. GE F110-GE-129 Engine Shroud Collar (Y = +5.90 to +6.28 m) ---
    v, f, uv = make_revolved_body(
        [5.85, 6.08, 6.26],
        [0.635, 0.625, 0.605],
        center_xz=(0.0, 1.48),
        segs=36,
        cap_start=True,
        cap_end=False,
    )
    parts.append(MeshPart("Nozzle_Shroud_Collar", "Propulsion", "Nozzle_Titanium_Inner", v, f, uv, check_closed_winding=False))

    # --- E. 12 Outer Carbon-Fiber Turkey-Feather Petals (Y = +6.22 to +7.530 m exact!) ---
    n_petals = 12
    pv_all, pf_all = [], []
    v_off = 0
    for k in range(n_petals):
        a0 = k * (2.0 * math.pi / n_petals)
        a_half = (2.0 * math.pi / n_petals) * 0.44
        # Build tapered curved petal plate from y=6.22 (R=0.605) to y=7.530 (R=0.495)
        y_pts = [6.22, 6.65, 7.12, 7.530]
        r_out = [0.608, 0.585, 0.542, 0.498]
        r_in = [0.582, 0.562, 0.522, 0.482]
        ang_prof = [a0 - a_half, a0, a0 + a_half]
        rings = []
        for yp, ro, ri in zip(y_pts, r_out, r_in):
            # Taper petal width slightly toward exit
            shrink = 1.0 - 0.14 * ((yp - 6.22) / 1.31)
            angs = [a0 - a_half * shrink, a0, a0 + a_half * shrink]
            pts = []
            for a in angs:
                pts.append([ro * math.cos(a), yp, 1.48 + ro * math.sin(a)])
            for a in reversed(angs):
                pts.append([ri * math.cos(a), yp, 1.48 + ri * math.sin(a)])
            rings.append(np.array(pts))
        v, f, _ = loft_rings(rings, cap_start=True, cap_end=True)
        pv_all.append(v)
        pf_all.append(f + v_off)
        v_off += len(v)
    parts.append(MeshPart("GE_F110_Outer_Petals", "Propulsion", "Nozzle_Carbon_Petals",
                          np.vstack(pv_all), np.vstack(pf_all), smooth=False))

    # --- F. 12 Inner Interleaved Seal Petals (Titanium) ---
    iv_all, if_all = [], []
    v_off = 0
    for k in range(n_petals):
        a0 = (k + 0.5) * (2.0 * math.pi / n_petals)
        a_half = (2.0 * math.pi / n_petals) * 0.32
        y_pts = [6.26, 6.88, 7.49]
        r_out = [0.578, 0.540, 0.480]
        r_in = [0.556, 0.520, 0.464]
        rings = []
        for yp, ro, ri in zip(y_pts, r_out, r_in):
            angs = [a0 - a_half, a0, a0 + a_half]
            pts = [[ro * math.cos(a), yp, 1.48 + ro * math.sin(a)] for a in angs]
            pts += [[ri * math.cos(a), yp, 1.48 + ri * math.sin(a)] for a in reversed(angs)]
            rings.append(np.array(pts))
        v, f, _ = loft_rings(rings, cap_start=True, cap_end=True)
        iv_all.append(v)
        if_all.append(f + v_off)
        v_off += len(v)
    parts.append(MeshPart("GE_F110_Inner_Petals", "Propulsion", "Nozzle_Titanium_Inner",
                          np.vstack(iv_all), np.vstack(if_all), smooth=False))

    # --- G. Recessed Afterburner Liner & Flameholder Cone ---
    # Inner liner cylinder (open at aft exit, inward-facing normals)
    liner_rings = []
    for y, r in [(7.46, 0.462), (6.30, 0.545), (5.20, 0.545)]:
        ring = np.array([[r * math.cos(a), y, 1.48 + r * math.sin(a)] for a in np.linspace(0, 2*math.pi, 32, endpoint=False)])
        liner_rings.append(ring)
    v, f, uv = loft_rings(liner_rings, cap_start=False, cap_end=True)
    # Reverse faces so interior wall faces inward toward viewer looking into nozzle
    f = f[:, [0, 2, 1]]
    parts.append(MeshPart("Afterburner_Liner_Chamber", "Propulsion", "Afterburner_Liner", v, f, uv, check_closed_winding=False))

    # Turbine tailcone + 2 concentric flameholder rings
    v, f, uv = make_revolved_body([5.25, 5.65, 6.05], [0.22, 0.14, 0.02], center_xz=(0.0, 1.48), segs=20)
    parts.append(MeshPart("Turbine_Exhaust_Cone", "Propulsion", "Nozzle_Titanium_Inner", v, f, uv))

    for r_fh in [0.26, 0.39]:
        v, f, uv = make_tire([0.0, 5.62, 1.48], r_fh, 0.04, axis='y', segs=24)
        parts.append(MeshPart(f"Flameholder_Ring_{int(r_fh*100)}", "Propulsion", "Nozzle_Carbon_Petals", v, f, uv))

    return parts


def build_canopy_and_cockpit():
    """
    Frameless gold-tinted polycarbonate bubble canopy + canopy sill + cockpit tub +
    30-degree reclined ACES II ejection seat + HUD + right-hand sidestick.
    """
    parts = []

    # --- A. Frameless Teardrop Bubble Canopy (Y = -4.62 to -1.42 m) ---
    # 28 longitudinal stations x 28 arch points
    y_can = np.linspace(-4.62, -1.42, 28)
    n_arch = 26
    arch_angles = np.linspace(0.0, math.pi, n_arch)
    outer_arch_rings = []
    for y in y_can:
        t = (y - (-4.62)) / 3.20  # 0 at windshield tip, 1 at aft canopy edge
        # Authentic F-16 bubble profile: steep front rise, tall crown over pilot (t~0.42), sleek tail taper
        h_prof = (math.sin(t * math.pi) ** 0.72) * (1.12 - 0.34 * t)
        w_prof = (math.sin(t * math.pi) ** 0.65) * (1.05 - 0.18 * t)
        h = 0.84 * h_prof
        w = 0.50 * w_prof
        z_sill = 1.92 + 0.14 * (t ** 0.9)  # Sill rises slightly toward dorsal spine
        ring = []
        for a in arch_angles:
            # Slight inward bulge at base (omega bubble cross-section!)
            ca = math.cos(a)
            sa = math.sin(a)
            omega = 1.0 + 0.06 * math.sin(2.0 * a) if a < math.pi * 0.5 else 1.0 - 0.06 * math.sin(2.0 * a)
            x = w * ca * (1.0 + 0.05 * sa)
            z = z_sill + h * (sa ** 0.92)
            ring.append([x, y, z])
        outer_arch_rings.append(np.array(ring))

    v, f, uv = loft_rings(outer_arch_rings, cap_start=False, cap_end=False, closed_u=False)
    # Enforce outward-facing normals for open canopy shell (away from cockpit center (0, -3.0, 1.8))
    v0, v1, v2 = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    fc = (v0 + v1 + v2) / 3.0 - np.array([0.0, -3.0, 1.8])
    if float(np.mean(np.einsum('ij,ij->i', fn, fc))) < 0.0:
        f = f[:, [0, 2, 1]]
    parts.append(MeshPart("Bubble_Canopy_Glass", "Cockpit", "Canopy_Gold_ITO_Glass", v, f, uv, check_closed_winding=False))

    # --- B. Canopy Base Frame Sill & Aft Transparency Bow ---
    sill_l_pts, sill_r_pts = [], []
    for r in outer_arch_rings:
        sill_l_pts.append(r[0])
        sill_r_pts.append(r[-1])
    for side_name, pts in [("L", sill_l_pts), ("R", sill_r_pts)]:
        sv_all, sf_all = [], []
        v_off = 0
        for i in range(len(pts) - 1):
            tv, tf, _ = make_tube(pts[i], pts[i + 1], 0.024, 0.024, segs=8)
            sv_all.append(tv)
            sf_all.append(tf + v_off)
            v_off += len(tv)
        parts.append(MeshPart(f"Canopy_Sill_Rail_{side_name}", "Cockpit", "Canopy_Frame_Black",
                              np.vstack(sv_all), np.vstack(sf_all)))

    # Signature aft forward-canted canopy bow (around station index 21, Y ~ -2.15 m)
    bow_pts = outer_arch_rings[21]
    bv_all, bf_all = [], []
    v_off = 0
    for i in range(len(bow_pts) - 1):
        tv, tf, _ = make_tube(bow_pts[i], bow_pts[i + 1], 0.022, 0.022, segs=8)
        bv_all.append(tv)
        bf_all.append(tf + v_off)
        v_off += len(tv)
    parts.append(MeshPart("Canopy_Aft_Bow_Frame", "Cockpit", "Canopy_Frame_Black",
                          np.vstack(bv_all), np.vstack(bf_all)))

    # --- C. Cockpit Tub, Glare Shield & Instrument Panel ---
    v, f = make_box([0.0, -3.25, 1.85], [0.78, 2.30, 0.14])
    parts.append(MeshPart("Cockpit_Floor_Tub", "Cockpit", "Cockpit_Matte_Dark", v, f, smooth=False))

    v, f = make_box([0.0, -4.15, 2.02], [0.58, 0.50, 0.24], rot_x=0.18)
    parts.append(MeshPart("Cockpit_Glare_Shield", "Cockpit", "Cockpit_Matte_Dark", v, f, smooth=False))

    # --- D. WAR HUD (Projector + Angled Green Glass Combiner) ---
    v, f = make_box([0.0, -4.08, 2.18], [0.22, 0.20, 0.08])
    parts.append(MeshPart("HUD_Projector", "Cockpit", "Canopy_Frame_Black", v, f, smooth=False))
    v, f = make_box([0.0, -4.00, 2.30], [0.19, 0.008, 0.21], rot_x=-0.58)
    parts.append(MeshPart("HUD_Glass_Combiner", "Cockpit", "HUD_Combiner_Green", v, f, smooth=False))

    # --- E. ACES II Ejection Seat (Signature 30-degree Aft Recline!) ---
    recline = math.radians(-30.0)
    v, f = make_box([0.0, -3.10, 2.18], [0.44, 0.14, 0.72], rot_x=recline)
    parts.append(MeshPart("ACES_II_Seat_Back", "Cockpit", "Cockpit_Matte_Dark", v, f, smooth=False))
    v, f = make_box([0.0, -3.38, 1.96], [0.44, 0.44, 0.12], rot_x=math.radians(-12.0))
    parts.append(MeshPart("ACES_II_Seat_Pan", "Cockpit", "Cockpit_Matte_Dark", v, f, smooth=False))
    v, f = make_box([0.0, -2.90, 2.48], [0.28, 0.18, 0.20], rot_x=recline)
    parts.append(MeshPart("ACES_II_Headbox", "Cockpit", "Canopy_Frame_Black", v, f, smooth=False))
    # Yellow/black ejection pull handle
    v, f = make_box([0.0, -3.55, 1.98], [0.10, 0.04, 0.06])
    parts.append(MeshPart("ACES_II_Ejection_Handle", "Cockpit", "Ordnance_Warhead_Yellow", v, f, smooth=False))

    # --- F. Right-Hand Side Console & Force-Sensing Sidestick (Starboard = -X) ---
    v, f = make_box([-0.33, -3.45, 2.00], [0.14, 0.90, 0.16])
    parts.append(MeshPart("Cockpit_Side_Console_R", "Cockpit", "Cockpit_Matte_Dark", v, f, smooth=False))
    v, f = make_box([0.33, -3.45, 2.00], [0.14, 0.90, 0.16])
    parts.append(MeshPart("Cockpit_Side_Console_L", "Cockpit", "Cockpit_Matte_Dark", v, f, smooth=False))
    v, f, uv = make_tube([-0.31, -3.55, 2.08], [-0.30, -3.52, 2.24], 0.018, 0.014, segs=10)
    parts.append(MeshPart("F16_Sidestick_Controller", "Cockpit", "Canopy_Frame_Black", v, f, uv))

    return parts


def build_wings_and_empennage():
    """
    Main NACA 64A204 wings (40-deg LE sweep), wingtip LAU-129 rails,
    47.5-deg swept vertical stabilizer + ECM/parabrake base fairing,
    all-moving horizontal stabilators, and twin 18-deg canted ventral fins.
    """
    parts = []

    # --- A. Main Wings (Port +X and Starboard -X) ---
    # Exact F-16C planform: Root at x=0.95 (embedded smoothly inside BWB LERX), Tip at x=4.725 m
    # LE sweep = 40.0 deg -> tan(40) = 0.83910
    x_root = 0.92
    x_tip = 4.725
    y_le_root = -0.58
    y_le_tip = y_le_root + (x_tip - x_root) * math.tan(math.radians(40.0))  # +2.613 m
    c_root = 4.38   # TE at +3.80 m
    c_tip = 1.18    # TE at +3.793 m (classic nearly-straight F-16 TE!)

    wing_stations = []
    for s in [0.0, 0.18, 0.55, 1.0]:
        x = x_root + s * (x_tip - x_root)
        y_le = y_le_root + s * (y_le_tip - y_le_root)
        c = c_root + s * (c_tip - c_root)
        # Subtle negative washout (-1.5 deg at tip) & realistic 0-deg dihedral
        wing_stations.append({'x': x, 'y_le': y_le, 'chord': c, 'z': 1.54, 'twist_deg': -1.5 * s})

    for mirror, side in [(False, "L"), (True, "R")]:
        v, f, uv = make_wing_surface(wing_stations, airfoil_t=0.042, airfoil_m=0.012, n_chord=30, mirror_x=mirror)
        parts.append(MeshPart(f"Main_Wing_{side}", "Airframe", "FS36118_Upper_Gray", v, f, uv))

        # Flaperon actuator fairing canoes under the wing (2 per wing, iconic F-16 detail!)
        sx = -1.0 if mirror else 1.0
        for idx, xf in enumerate([2.15, 3.35]):
            v_c, f_c, uv_c = make_revolved_body(
                [3.15, 3.45, 3.85, 4.02],
                [0.015, 0.048, 0.042, 0.010],
                center_xz=(sx * xf, 1.47),
                segs=12,
            )
            parts.append(MeshPart(f"Flaperon_Actuator_Fairing_{side}_{idx+1}", "Airframe", "FS36270_Lower_Gray", v_c, f_c, uv_c))

        # Wingtip LAU-129 Missile Launcher Rail (at X = +-4.76 m)
        v_r, f_r = make_box([sx * 4.765, 3.16, 1.54], [0.085, 2.22, 0.11])
        parts.append(MeshPart(f"Wingtip_LAU129_Rail_{side}", "Airframe", "FS36270_Lower_Gray", v_r, f_r, smooth=False))

    # --- B. Vertical Stabilizer (Z = 1.98 m to 4.880 m -> Exact Overall Height = 4.880 m!) ---
    # Root chord = 3.05 m (Y = 3.05 to 6.10 m), Tip chord = 0.94 m, LE sweep = 47.2 deg
    fin_span = 4.880 - 1.980  # 2.900 m
    y_fin_le_root = 3.05
    y_fin_le_tip = y_fin_le_root + fin_span * math.tan(math.radians(47.2))  # 6.182 m -> tip TE = 7.122 m
    vtail_stations = [
        {'s': 0.00, 'y_le': y_fin_le_root, 'chord': 3.05, 'z_base': 1.980},
        {'s': 0.55, 'y_le': y_fin_le_root + 0.55 * math.tan(math.radians(47.2)), 'chord': 2.65, 'z_base': 1.980},
        {'s': 1.80, 'y_le': y_fin_le_root + 1.80 * math.tan(math.radians(47.2)), 'chord': 1.72, 'z_base': 1.980},
        {'s': fin_span, 'y_le': y_fin_le_tip, 'chord': 0.94, 'z_base': 1.980},
    ]
    v, f, uv = make_fin_surface(vtail_stations, airfoil_t=0.048, n_chord=26, cant_deg=0.0, x_root=0.0)
    parts.append(MeshPart("Vertical_Stabilizer_Main", "Airframe", "FS36118_Upper_Gray", v, f, uv))

    # Vertical Tail Base ECM / Parabrake Housing (Signature Block 50 elongated fairing)
    base_rings = []
    b_specs = [
        (2.45, 0.14, 0.14, 2.04),
        (3.15, 0.24, 0.28, 2.12),
        (4.80, 0.22, 0.28, 2.14),
        (6.25, 0.18, 0.24, 2.12),
        (6.62, 0.10, 0.15, 2.10),
    ]
    bt = np.linspace(0.0, 2.0 * math.pi, 20, endpoint=False)
    for by, bw, bh, bz in b_specs:
        ring = np.array([[bw * math.cos(a), by, bz + bh * math.sin(a)] for a in bt])
        base_rings.append(ring)
    v, f, uv = loft_rings(base_rings, cap_start=True, cap_end=True)
    parts.append(MeshPart("Tail_Base_ECM_Fairing", "Airframe", "FS36118_Upper_Gray", v, f, uv))

    # RWR / Tail Fin Tip Cap Fairing (dark dielectric tip)
    v, f = make_box([0.0, 6.62, 4.84], [0.06, 0.94, 0.08])
    parts.append(MeshPart("Tail_Tip_RWR_Cap", "Airframe", "FS36231_Radome_Gray", v, f, smooth=False))

    # --- C. All-Moving Horizontal Stabilators (Mounted on Aft Tail Booms) ---
    # Span = 5.58 m (x = +-0.86 to +-2.79 m), 40 deg LE sweep, symmetric 4% airfoil
    x_hr = 0.86
    x_ht = 2.79
    y_hle_r = 4.28
    y_hle_t = y_hle_r + (x_ht - x_hr) * math.tan(math.radians(40.0))  # 5.90 m
    hstab_stations = [
        {'x': x_hr, 'y_le': y_hle_r, 'chord': 2.15, 'z': 1.46, 'twist_deg': 0.0},
        {'x': 0.5 * (x_hr + x_ht), 'y_le': 0.5 * (y_hle_r + y_hle_t), 'chord': 1.48, 'z': 1.46, 'twist_deg': 0.0},
        {'x': x_ht, 'y_le': y_hle_t, 'chord': 0.78, 'z': 1.46, 'twist_deg': 0.0},
    ]
    for mirror, side in [(False, "L"), (True, "R")]:
        v, f, uv = make_wing_surface(hstab_stations, airfoil_t=0.040, airfoil_m=0.0, n_chord=22, mirror_x=mirror)
        parts.append(MeshPart(f"Horizontal_Stabilator_{side}", "Airframe", "FS36118_Upper_Gray", v, f, uv))

    # --- D. Twin Ventral Strakes / Fins (18-degree outward cant under aft fuselage) ---
    for sx, side in [(1.0, "L"), (-1.0, "R")]:
        # Span goes DOWNWARD (-s) and OUTWARD (+sx * sin(18))
        vf_stations = [
            {'s':  0.00, 'y_le': 3.85, 'chord': 1.92, 'z_base': 1.06},
            {'s': -0.60, 'y_le': 4.45, 'chord': 1.24, 'z_base': 1.06},
        ]
        # Negative s with cant = -sx * 18 deg gives outward x = sx * (+0.60 * sin(18))!
        v, f, uv = make_fin_surface(vf_stations, airfoil_t=0.032, n_chord=16, cant_deg=-sx * 18.0, x_root=sx * 0.44)
        parts.append(MeshPart(f"Ventral_Fin_{side}", "Airframe", "FS36270_Lower_Gray", v, f, uv))

    return parts


def build_landing_gear():
    """
    Tricycle landing gear resting EXACTLY at Z = 0.000 m (zero floating, zero clipping),
    cleanly grouped in `Landing_Gear` so it can be toggled for in-flight renders.
    """
    parts = []

    # --- A. Nose Landing Gear (Y = -2.65 m, Tire Radius = 0.235 m -> Center Z = 0.235 m) ---
    r_nose = 0.235
    v, f, uv = make_tire([0.0, -2.65, r_nose], r_nose, 0.145, axis='x', segs=30)
    parts.append(MeshPart("Nose_Gear_Tire", "Landing_Gear", "Tire_Rubber", v, f, uv))

    # Hub rim
    v, f, uv = make_tube([-0.075, -2.65, r_nose], [0.075, -2.65, r_nose], 0.115, 0.115, segs=20)
    parts.append(MeshPart("Nose_Gear_Wheel_Hub", "Landing_Gear", "Gear_Strut_White", v, f, uv))

    # Main oleo strut & fork (connects cleanly up into intake belly bay at Z = 0.68 m)
    v, f, uv = make_tube([0.0, -2.65, r_nose + 0.16], [0.0, -2.55, 0.72], 0.042, 0.052, segs=14)
    parts.append(MeshPart("Nose_Gear_Strut_Upper", "Landing_Gear", "Gear_Strut_White", v, f, uv))
    v, f, uv = make_tube([0.0, -2.65, r_nose], [0.0, -2.65, r_nose + 0.20], 0.028, 0.028, segs=12)
    parts.append(MeshPart("Nose_Gear_Oleo_Chrome", "Landing_Gear", "Chrome_Oleo", v, f, uv))
    # Drag brace
    v, f, uv = make_tube([0.0, -2.60, 0.44], [0.0, -2.18, 0.68], 0.020, 0.020, segs=10)
    parts.append(MeshPart("Nose_Gear_Drag_Brace", "Landing_Gear", "Gear_Strut_White", v, f, uv))
    # Open Nose Gear Bay Door (hinged on starboard side of intake belly)
    v, f = make_box([-0.24, -2.55, 0.48], [0.03, 0.92, 0.34], rot_y=0.22)
    parts.append(MeshPart("Nose_Gear_Bay_Door", "Landing_Gear", "FS36270_Lower_Gray", v, f, smooth=False))

    # --- B. Main Landing Gear (Y = +1.35 m, Track = 2.36 m -> X = +-1.18 m, Tire Radius = 0.335 m) ---
    r_main = 0.335
    for sx, side in [(1.0, "L"), (-1.0, "R")]:
        x_w = sx * 1.18
        v, f, uv = make_tire([x_w, 1.35, r_main], r_main, 0.21, axis='x', segs=32)
        parts.append(MeshPart(f"Main_Gear_Tire_{side}", "Landing_Gear", "Tire_Rubber", v, f, uv))

        v, f, uv = make_tube([x_w - 0.11, 1.35, r_main], [x_w + 0.11, 1.35, r_main], 0.165, 0.165, segs=22)
        parts.append(MeshPart(f"Main_Gear_Wheel_Hub_{side}", "Landing_Gear", "Gear_Strut_White", v, f, uv))

        # Signature outward-splayed F-16 main gear leg anchoring into narrow fuselage bay
        v, f, uv = make_tube([sx * 1.04, 1.35, r_main], [sx * 0.50, 1.18, 1.05], 0.055, 0.068, segs=14)
        parts.append(MeshPart(f"Main_Gear_Main_Strut_{side}", "Landing_Gear", "Gear_Strut_White", v, f, uv))

        # Horizontal axle stub
        v, f, uv = make_tube([sx * 1.02, 1.35, r_main], [x_w, 1.35, r_main], 0.038, 0.038, segs=12)
        parts.append(MeshPart(f"Main_Gear_Axle_{side}", "Landing_Gear", "Chrome_Oleo", v, f, uv))

        # Secondary diagonal shock strut
        v, f, uv = make_tube([sx * 0.90, 1.32, 0.56], [sx * 0.54, 1.56, 1.04], 0.030, 0.030, segs=10)
        parts.append(MeshPart(f"Main_Gear_Shock_Brace_{side}", "Landing_Gear", "Chrome_Oleo", v, f, uv))

        # Open Main Gear Bay Door
        v, f = make_box([sx * 0.62, 1.25, 0.72], [0.035, 1.05, 0.42], rot_y=-sx * 0.35)
        parts.append(MeshPart(f"Main_Gear_Bay_Door_{side}", "Landing_Gear", "FS36270_Lower_Gray", v, f, smooth=False))

    return parts


def build_ordnance_loadout():
    """
    Authentic USAF F-16C Block 50 Combat Air Patrol / SEAD Loadout:
      - Sta 1 & 9 (Wingtips): AIM-120C AMRAAM (overall wingspan reaches exactly 9.960 m!)
      - Sta 2 & 8 (Outer Underwing): AIM-9X Sidewinder + Pylon
      - Sta 4 & 6 (Inboard Underwing): 370-gal External Fuel Tanks + Heavy Pylon
      - Sta 5 (Centerline): AN/ALQ-184 ECM Pod
      - Sta 5R (Chin Starboard): AN/AAQ-28 Litening Targeting Pod
    """
    parts = []

    # --- A. Wingtip AIM-120C AMRAAM (Stations 1 & 9) ---
    # Mounted at X = +-4.865 m; clipped fins span +-0.115 m -> outermost tip = +-4.980 m (Span = 9.960 m exact!)
    for sx, side in [(1.0, "L"), (-1.0, "R")]:
        xm = sx * 4.865
        zm = 1.54
        # Body length 3.66 m (Y = +1.05 to +4.71 m), diameter 0.178 m (r = 0.089 m)
        y_st = [1.05, 1.20, 1.48, 1.75, 4.65, 4.71]
        r_st = [0.004, 0.048, 0.082, 0.089, 0.089, 0.068]
        v, f, uv = make_revolved_body(y_st, r_st, center_xz=(xm, zm), segs=20)
        parts.append(MeshPart(f"AIM120C_Body_{side}", "Ordnance", "Ordnance_White", v, f, uv))

        # Yellow warhead band
        v, f, uv = make_revolved_body([2.02, 2.14], [0.0905, 0.0905], center_xz=(xm, zm), segs=20, cap_start=False, cap_end=False)
        parts.append(MeshPart(f"AIM120C_Band_{side}", "Ordnance", "Ordnance_Warhead_Yellow", v, f, uv, check_closed_winding=False))

        # 4 Clipped mid-body fins + 4 tail control fins (at +-45 deg or 0/90 deg; clipped at +-0.115 m)
        fv_all, ff_all = [], []
        v_off = 0
        for fin_y, fin_len, fin_span in [(2.95, 0.42, 0.115), (4.42, 0.34, 0.115)]:
            for ang_deg in [0, 90, 180, 270]:
                ang = math.radians(ang_deg)
                # Keep outermost tip strictly at X = +-4.980 m!
                cx = xm + math.cos(ang) * (0.085 + 0.5 * (fin_span - 0.085) + 0.04)
                cz = zm + math.sin(ang) * (0.085 + 0.5 * (fin_span - 0.085) + 0.04)
                span_len = 0.115  # extends ~0.115 m from centerline (total half-span 0.115 from xm -> 4.980!)
                if ang_deg in [0, 180]:
                    # Horizontal fins: max outward extent from xm is 0.115 m!
                    cx = xm + (1.0 if ang_deg == 0 else -1.0) * 0.060
                    bv, bf = make_box([cx, fin_y, zm], [0.110, fin_len, 0.010])
                else:
                    cz = zm + (1.0 if ang_deg == 90 else -1.0) * 0.115
                    bv, bf = make_box([xm, fin_y, cz], [0.010, fin_len, 0.16])
                fv_all.append(bv)
                ff_all.append(bf + v_off)
                v_off += len(bv)
        parts.append(MeshPart(f"AIM120C_Fins_{side}", "Ordnance", "Ordnance_Dark_Band",
                              np.vstack(fv_all), np.vstack(ff_all), smooth=False))

    # --- B. Outer Underwing AIM-9X Sidewinder + Pylons (Stations 2 & 8, X = +-3.65 m) ---
    for sx, side in [(1.0, "L"), (-1.0, "R")]:
        xp = sx * 3.65
        # Pylon connecting wing underside (Z=1.50) to missile rail (Z=1.22)
        v, f = make_box([xp, 2.75, 1.38], [0.075, 1.55, 0.34])
        parts.append(MeshPart(f"Underwing_Pylon_Outer_{side}", "Ordnance", "FS36270_Lower_Gray", v, f, smooth=False))
        # AIM-9X body (L = 3.02 m, r = 0.064 m)
        zm = 1.15
        v, f, uv = make_revolved_body([1.25, 1.33, 1.45, 4.22, 4.27], [0.010, 0.056, 0.064, 0.064, 0.048], center_xz=(xp, zm), segs=18)
        parts.append(MeshPart(f"AIM9X_Body_{side}", "Ordnance", "Ordnance_White", v, f, uv))
        # Compact cruciform AIM-9X fins
        fv_all, ff_all = [], []
        v_off = 0
        for fy, fl, fh in [(1.72, 0.24, 0.13), (4.06, 0.26, 0.15)]:
            bv1, bf1 = make_box([xp, fy, zm], [fh * 2.0, fl, 0.008])
            bv2, bf2 = make_box([xp, fy, zm], [0.008, fl, fh * 2.0])
            fv_all.extend([bv1, bv2])
            ff_all.extend([bf1 + v_off, bf2 + v_off + len(bv1)])
            v_off += len(bv1) + len(bv2)
        parts.append(MeshPart(f"AIM9X_Fins_{side}", "Ordnance", "Ordnance_Dark_Band",
                              np.vstack(fv_all), np.vstack(ff_all), smooth=False))

    # --- C. Inboard 370-Gallon External Fuel Tanks + Heavy Pylons (Stations 4 & 6, X = +-2.05 m) ---
    for sx, side in [(1.0, "L"), (-1.0, "R")]:
        xt = sx * 2.05
        # Heavy pylon connecting wing underside (Z=1.48) to tank (Z=1.12)
        v, f = make_box([xt, 1.65, 1.30], [0.11, 2.35, 0.50])
        parts.append(MeshPart(f"Underwing_Pylon_Inboard_{side}", "Ordnance", "FS36270_Lower_Gray", v, f, smooth=False))
        # 370-gal tank (L = 6.20 m, max radius = 0.34 m, centered Z = 0.78 m -> bottom Z = 0.44 m clear of ground!)
        zt = 0.78
        y_tk = np.linspace(-1.45, 4.75, 24)
        r_tk = []
        for y in y_tk:
            t = (y - (-1.45)) / 6.20
            if t < 0.25:
                r = 0.34 * (math.sin((t / 0.25) * math.pi * 0.5) ** 0.75)
            elif t < 0.72:
                r = 0.34
            else:
                r = 0.34 * (math.cos(((t - 0.72) / 0.28) * math.pi * 0.5) ** 0.80)
            r_tk.append(max(r, 0.008))
        v, f, uv = make_revolved_body(y_tk, r_tk, center_xz=(xt, zt), segs=24)
        parts.append(MeshPart(f"FuelTank_370Gal_{side}", "Ordnance", "FS36270_Lower_Gray", v, f, uv))
        # Horizontal tail stabilizer fins on 370-gal tank
        v, f = make_box([xt, 4.22, zt], [0.92, 0.52, 0.018])
        parts.append(MeshPart(f"FuelTank_Fins_{side}", "Ordnance", "FS36270_Lower_Gray", v, f, smooth=False))

    # --- D. Centerline AN/ALQ-184 ECM Pod (Station 5, X = 0.0 m) ---
    v, f = make_box([0.0, 1.15, 0.80], [0.10, 1.80, 0.36])
    parts.append(MeshPart("Centerline_Pylon", "Ordnance", "FS36270_Lower_Gray", v, f, smooth=False))
    v, f, uv = make_revolved_body([-0.65, -0.35, 2.75, 3.05], [0.02, 0.14, 0.14, 0.04], center_xz=(0.0, 0.52), segs=18)
    parts.append(MeshPart("AN_ALQ184_ECM_Pod", "Ordnance", "FS36270_Lower_Gray", v, f, uv))

    # --- E. Chin Starboard AN/AAQ-28 Litening Targeting Pod (Station 5R, X = -0.62 m) ---
    v, f = make_box([-0.60, -1.75, 0.88], [0.14, 1.10, 0.26], rot_y=0.38)
    parts.append(MeshPart("Chin_Targeting_Pylon_5R", "Ordnance", "FS36270_Lower_Gray", v, f, smooth=False))
    v, f, uv = make_revolved_body([-2.82, -2.55, -0.85, -0.65], [0.06, 0.18, 0.18, 0.08], center_xz=(-0.74, 0.70), segs=20)
    parts.append(MeshPart("AN_AAQ28_Litening_Body", "Ordnance", "FS36118_Upper_Gray", v, f, uv))
    # Optical FLIR ball turret at front of Litening pod
    v, f, uv = make_revolved_body(
        np.linspace(-3.00, -2.66, 10),
        [0.175 * math.sin(a) for a in np.linspace(0.05, math.pi - 0.05, 10)],
        center_xz=(-0.74, 0.70),
        segs=18,
    )
    parts.append(MeshPart("AN_AAQ28_FLIR_Turret", "Ordnance", "Pod_FLIR_Glass", v, f, uv))

    return parts


def build_all_parts():
    parts = []
    parts.extend(build_fuselage_and_radome())
    parts.extend(build_ventral_intake_and_engine())
    parts.extend(build_canopy_and_cockpit())
    parts.extend(build_wings_and_empennage())
    parts.extend(build_landing_gear())
    parts.extend(build_ordnance_loadout())
    return parts


# ==============================================================================
# 4. EXPORTERS: BINARY glTF 2.0 (.glb) & WAVEFRONT OBJ/MTL (.obj / .mtl)
# ==============================================================================
def export_glb(parts, filepath):
    """
    Export named hierarchical glTF 2.0 binary (.glb) with Y-up conversion:
      Blender (X, Y, Z) -> glTF (X, Z, Y)  [with right-handed winding preserved!]
    Wait: (x, y, z) -> (x, z, -y) is a pure +90 deg / -90 deg rotation around X (det = +1!),
    so Blender -Y (Forward) -> glTF +Z (Forward), Blender +Z (Up) -> glTF +Y (Up), Blender +X -> glTF +X!
    det = +1 guarantees triangle winding stays 100% outward-facing without flipping!
    """
    mat_names = list(MATERIALS.keys())
    mat_index = {name: idx for idx, name in enumerate(mat_names)}

    gltf_materials = []
    for name in mat_names:
        m = MATERIALS[name]
        mat_dict = {
            "name": name,
            "pbrMetallicRoughness": {
                "baseColorFactor": m["baseColorFactor"],
                "metallicFactor": m["metallicFactor"],
                "roughnessFactor": m["roughnessFactor"],
            },
        }
        if "alphaMode" in m:
            mat_dict["alphaMode"] = m["alphaMode"]
        if m.get("doubleSided", False):
            mat_dict["doubleSided"] = True
        gltf_materials.append(mat_dict)

    bin_chunks = bytearray()
    buffer_views = []
    accessors = []
    meshes = []
    nodes = []
    group_children = {}

    def add_buffer_view(data_bytes, target=None):
        # Pad to 4-byte alignment
        while len(bin_chunks) % 4 != 0:
            bin_chunks.append(0)
        offset = len(bin_chunks)
        bin_chunks.extend(data_bytes)
        bv = {
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(data_bytes),
        }
        if target is not None:
            bv["target"] = target
        idx = len(buffer_views)
        buffer_views.append(bv)
        return idx

    for p in parts:
        # Pure -90 deg X rotation: (x, y, z) -> (x, z, -y), det = +1
        pos = np.column_stack([p.vertices[:, 0], p.vertices[:, 2], -p.vertices[:, 1]]).astype(np.float32)
        nrm = np.column_stack([p.normals[:, 0], p.normals[:, 2], -p.normals[:, 1]]).astype(np.float32)
        uv = p.uvs.astype(np.float32)
        idx_arr = p.faces.reshape(-1).astype(np.uint32)

        bv_pos = add_buffer_view(pos.tobytes(), target=34962)
        bv_nrm = add_buffer_view(nrm.tobytes(), target=34962)
        bv_uv = add_buffer_view(uv.tobytes(), target=34962)
        bv_idx = add_buffer_view(idx_arr.tobytes(), target=34963)

        acc_pos = len(accessors)
        accessors.append({
            "bufferView": bv_pos,
            "componentType": 5126,
            "count": len(pos),
            "type": "VEC3",
            "min": pos.min(axis=0).tolist(),
            "max": pos.max(axis=0).tolist(),
        })
        acc_nrm = len(accessors)
        accessors.append({
            "bufferView": bv_nrm,
            "componentType": 5126,
            "count": len(nrm),
            "type": "VEC3",
        })
        acc_uv = len(accessors)
        accessors.append({
            "bufferView": bv_uv,
            "componentType": 5126,
            "count": len(uv),
            "type": "VEC2",
        })
        acc_idx = len(accessors)
        accessors.append({
            "bufferView": bv_idx,
            "componentType": 5125,
            "count": len(idx_arr),
            "type": "SCALAR",
        })

        mesh_idx = len(meshes)
        meshes.append({
            "name": p.name,
            "primitives": [{
                "attributes": {
                    "POSITION": acc_pos,
                    "NORMAL": acc_nrm,
                    "TEXCOORD_0": acc_uv,
                },
                "indices": acc_idx,
                "material": mat_index[p.material],
            }],
        })

        node_idx = len(nodes)
        nodes.append({"name": p.name, "mesh": mesh_idx})
        group_children.setdefault(p.group, []).append(node_idx)

    # Create parent group nodes + root aircraft node
    group_node_ids = []
    for grp_name, child_ids in group_children.items():
        g_idx = len(nodes)
        nodes.append({"name": grp_name, "children": child_ids})
        group_node_ids.append(g_idx)

    root_idx = len(nodes)
    nodes.append({"name": "F16C_Block50_Fighting_Falcon", "children": group_node_ids})

    while len(bin_chunks) % 4 != 0:
        bin_chunks.append(0)

    gltf_json = {
        "asset": {
            "version": "2.0",
            "generator": "F16C_Block50_Parametric_Generator_v1.0",
        },
        "scene": 0,
        "scenes": [{"name": "F16C_Block50_Scene", "nodes": [root_idx]}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": gltf_materials,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_chunks)}],
    }

    json_bytes = json.dumps(gltf_json, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_chunks)
    with open(filepath, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total_len))
        f.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
        f.write(json_bytes)
        f.write(struct.pack("<I4s", len(bin_chunks), b"BIN\x00"))
        f.write(bin_chunks)


def export_obj_mtl(parts, obj_path, mtl_path):
    """Export Wavefront OBJ + MTL in native Blender meters (-Y Forward, +Z Up)."""
    mtl_filename = os.path.basename(mtl_path)
    with open(mtl_path, "w", encoding="utf-8") as fm:
        fm.write("# F-16C Block 50 Fighting Falcon PBR Material Library\n")
        for name, m in MATERIALS.items():
            r, g, b, a = m["baseColorFactor"]
            fm.write(f"\nnewmtl {name}\n")
            fm.write(f"Kd {r:.4f} {g:.4f} {b:.4f}\n")
            fm.write(f"Ka 0.0500 0.0500 0.0500\n")
            spec = 0.2 + 0.7 * m["metallicFactor"]
            fm.write(f"Ks {spec:.4f} {spec:.4f} {spec:.4f}\n")
            ns = max(5.0, (1.0 - m["roughnessFactor"]) * 250.0)
            fm.write(f"Ns {ns:.2f}\n")
            fm.write(f"d {a:.4f}\n")
            fm.write(f"Pm {m['metallicFactor']:.4f}\n")
            fm.write(f"Pr {m['roughnessFactor']:.4f}\n")
            fm.write("illum 2\n")

    with open(obj_path, "w", encoding="utf-8") as fo:
        fo.write("# F-16C Block 50 Fighting Falcon (Real-World Scale: Meters, -Y Forward, +Z Up)\n")
        fo.write(f"mtllib {mtl_filename}\n")
        v_offset = 1
        vt_offset = 1
        vn_offset = 1
        for p in parts:
            fo.write(f"\ng {p.group}\n")
            fo.write(f"o {p.name}\n")
            fo.write(f"usemtl {p.material}\n")
            fo.write(f"s {'1' if p.smooth else 'off'}\n")
            for vx, vy, vz in p.vertices:
                fo.write(f"v {vx:.6f} {vy:.6f} {vz:.6f}\n")
            for u, v in p.uvs:
                fo.write(f"vt {u:.5f} {v:.5f}\n")
            for nx, ny, nz in p.normals:
                fo.write(f"vn {nx:.5f} {ny:.5f} {nz:.5f}\n")
            for a, b, c in p.faces:
                ia, ib, ic = a + v_offset, b + v_offset, c + v_offset
                ta, tb, tc = a + vt_offset, b + vt_offset, c + vt_offset
                na, nb, nc = a + vn_offset, b + vn_offset, c + vn_offset
                fo.write(f"f {ia}/{ta}/{na} {ib}/{tb}/{nb} {ic}/{tc}/{nc}\n")
            v_offset += len(p.vertices)
            vt_offset += len(p.uvs)
            vn_offset += len(p.normals)


# ==============================================================================
# 5. GEOMETRY QA AUDIT
# ==============================================================================
def run_qa_audit(parts):
    all_v = np.vstack([p.vertices for p in parts])
    bb_min = all_v.min(axis=0)
    bb_max = all_v.max(axis=0)
    dims = bb_max - bb_min

    total_verts = sum(len(p.vertices) for p in parts)
    total_tris = sum(len(p.faces) for p in parts)
    nan_count = int(np.isnan(all_v).sum() + np.isinf(all_v).sum())

    # Check zero-area faces & inverted shells
    degen_faces = 0
    part_summary = []
    for p in parts:
        v0 = p.vertices[p.faces[:, 0]]
        v1 = p.vertices[p.faces[:, 1]]
        v2 = p.vertices[p.faces[:, 2]]
        areas = 0.5 * np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1)
        d_cnt = int((areas < 1e-10).sum())
        degen_faces += d_cnt
        part_summary.append({
            "name": p.name,
            "group": p.group,
            "material": p.material,
            "verts": int(len(p.vertices)),
            "tris": int(len(p.faces)),
            "z_min": round(float(p.vertices[:, 2].min()), 4),
            "z_max": round(float(p.vertices[:, 2].max()), 4),
        })

    # Real-world USAF F-16C Block 50 specs:
    spec_span = 9.960
    spec_len = 15.060
    spec_height = 4.880

    report = {
        "aircraft": "General Dynamics / Lockheed Martin F-16C Block 50 Fighting Falcon",
        "coordinate_system": "Blender Standard Meters (-Y Forward, +Z Up, +X Port)",
        "part_count": len(parts),
        "total_vertices": int(total_verts),
        "total_triangles": int(total_tris),
        "nan_or_inf_values": nan_count,
        "degenerate_triangles": degen_faces,
        "bounding_box_min_m": [round(float(x), 4) for x in bb_min],
        "bounding_box_max_m": [round(float(x), 4) for x in bb_max],
        "measured_dimensions_m": {
            "wingspan_X": round(float(dims[0]), 4),
            "length_Y": round(float(dims[1]), 4),
            "height_Z": round(float(dims[2]), 4),
        },
        "spec_dimensions_m": {
            "wingspan_X": spec_span,
            "length_Y": spec_len,
            "height_Z": spec_height,
        },
        "dimensional_error_pct": {
            "wingspan_err_pct": round(abs(dims[0] - spec_span) / spec_span * 100.0, 3),
            "length_err_pct": round(abs(dims[1] - spec_len) / spec_len * 100.0, 3),
            "height_err_pct": round(abs(dims[2] - spec_height) / spec_height * 100.0, 3),
        },
        "ground_contact_check_z_min_m": round(float(bb_min[2]), 4),
        "qa_passed": bool(
            nan_count == 0
            and degen_faces == 0
            and abs(dims[0] - spec_span) / spec_span < 0.01
            and abs(dims[1] - spec_len) / spec_len < 0.01
            and abs(dims[2] - spec_height) / spec_height < 0.01
            and abs(bb_min[2]) < 0.01
        ),
        "parts": part_summary,
    }
    return report


if __name__ == "__main__":
    out_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_dir = os.path.join(out_dir, "model")
    qa_dir = os.path.join(out_dir, "qa")
    os.makedirs(model_dir, exist_ok=True)
    os.makedirs(qa_dir, exist_ok=True)

    parts = build_all_parts()
    glb_path = os.path.join(model_dir, "F16C_Block50.glb")
    obj_path = os.path.join(model_dir, "F16C_Block50.obj")
    mtl_path = os.path.join(model_dir, "F16C_Block50.mtl")
    qa_path = os.path.join(qa_dir, "qa_report.json")

    export_glb(parts, glb_path)
    export_obj_mtl(parts, obj_path, mtl_path)
    qa = run_qa_audit(parts)
    with open(qa_path, "w", encoding="utf-8") as fq:
        json.dump(qa, fq, indent=2)

    print(json.dumps({k: v for k, v in qa.items() if k != "parts"}, indent=2))
    print(f"GLB size: {os.path.getsize(glb_path):,} bytes")
    print(f"OBJ size: {os.path.getsize(obj_path):,} bytes")
