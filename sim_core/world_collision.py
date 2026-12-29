"""
sim_core/world_collision.py — Authoritative 3D solid obstacle, forest, terrain,
and mountain collision engine shared by JSBSim server & tests.

Consumes the single-source-of-truth collider packs generated from the actual
airport GLBs (tools/build_world_colliders.py) and Godot's WorldEnhancer forest
MultiMeshes (tools/export_godot_trees.gd):
  shared/world_colliders/{airport_id}.json
  shared/world_colliders/{airport_id}_trees.json

Coordinate frame: Three.js / Godot Y-up (meters):
  +X = East, -Z = North, +Y = Up
  Local aircraft frame: -Z = Nose (forward), +X = Right wing, +Y = Up (fin)
  Rotation: Euler YXZ (headingRad, pitchRad, rollRad) matching main.gd & main.js
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
COLLIDER_DIR = ROOT / "shared" / "world_colliders"
CELL_SIZE = 40.0

# Exact airframe structural hit spheres (local x, y, z, radius, part_name, gear_only)
# Measured directly from DA40NG_Trainer_v4.glb, Airbus_A320neo_v2.glb, F16C_Block50_v4.glb
AIRCRAFT_HIT_SPHERES: dict[str, list[tuple[float, float, float, float, str, bool]]] = {
    "da40": [
        (0.0, 0.05, -2.50, 0.48, "NOSE", False),
        (0.0, 0.25, -0.45, 0.65, "FUSELAGE", False),
        (0.0, 0.12, 2.30, 0.42, "TAILBOOM", False),
        (0.0, 0.85, 5.05, 0.32, "TAIL", False),
        (-2.8, 0.05, 0.10, 0.38, "WING_L", False),
        (-5.75, 0.18, 0.25, 0.28, "WING_L", False),
        (2.8, 0.05, 0.10, 0.38, "WING_R", False),
        (5.75, 0.18, 0.25, 0.28, "WING_R", False),
        (0.0, -0.835, -1.66, 0.185, "GEAR", True),
        (-1.485, -0.815, 0.38, 0.205, "GEAR", True),
        (1.485, -0.815, 0.38, 0.205, "GEAR", True),
    ],
    "a320": [
        (0.0, -0.45, -17.3, 1.55, "NOSE", False),
        (0.0, -0.35, -11.5, 1.95, "FUSELAGE", False),
        (0.0, -0.35, -3.5, 2.00, "FUSELAGE", False),
        (0.0, -0.25, 5.5, 1.95, "FUSELAGE", False),
        (0.0, 0.40, 14.5, 1.35, "FUSELAGE", False),
        (0.0, 7.20, 17.6, 0.70, "TAIL", False),
        (0.0, 3.80, 17.2, 0.65, "TAIL", False),
        (-5.80, -1.65, -4.6, 1.05, "ENGINE_L", False),
        (5.80, -1.65, -4.6, 1.05, "ENGINE_R", False),
        (-6.2, -0.60, -2.0, 0.75, "WING_L", False),
        (-11.8, -0.10, 1.5, 0.60, "WING_L", False),
        (-17.4, 0.55, 4.9, 0.45, "WING_L", False),
        (6.2, -0.60, -2.0, 0.75, "WING_R", False),
        (11.8, -0.10, 1.5, 0.60, "WING_R", False),
        (17.4, 0.55, 4.9, 0.45, "WING_R", False),
        (0.0, -3.65, -12.6, 0.40, "GEAR", True),
        (-3.8, -3.65, -0.9, 0.45, "GEAR", True),
        (3.8, -3.65, -0.9, 0.45, "GEAR", True),
    ],
    "f16": [
        (0.0, 1.56, -7.20, 0.34, "NOSE", False),
        (0.0, 1.50, -4.70, 0.55, "FUSELAGE", False),
        (0.0, 2.38, -3.20, 0.42, "CANOPY", False),
        (0.0, 1.55, 0.00, 0.78, "FUSELAGE", False),
        (0.0, 1.58, 4.20, 0.68, "FUSELAGE", False),
        (0.0, 1.58, 7.15, 0.48, "TAIL", False),
        (0.0, 4.80, 5.70, 0.32, "TAIL", False),
        (-2.55, 1.58, 0.90, 0.36, "WING_L", False),
        (-4.68, 1.60, 2.65, 0.28, "WING_L", False),
        (2.55, 1.58, 0.90, 0.36, "WING_R", False),
        (4.68, 1.60, 2.65, 0.28, "WING_R", False),
        (0.0, 0.28, -1.72, 0.22, "GEAR", True),
        (-1.18, 0.36, 2.28, 0.30, "GEAR", True),
        (1.18, 0.36, 2.28, 0.30, "GEAR", True),
    ],
}
AIRCRAFT_HIT_SPHERES["a320neo"] = AIRCRAFT_HIT_SPHERES["a320"]

# Exact mirror of WorldEnhancer._build_mountains() ridged fBm layers
_MOUNTAIN_LAYERS: dict[bool, list[dict[str, float]]] = {
    True: [
        {"r_in": 4400.0, "r_out": 6400.0, "h": 265.0, "freq": 0.00085, "seed": 1.3},
        {"r_in": 6200.0, "r_out": 9400.0, "h": 465.0, "freq": 0.00058, "seed": 5.7},
        {"r_in": 9200.0, "r_out": 13500.0, "h": 680.0, "freq": 0.00044, "seed": 11.2},
    ],
    False: [
        {"r_in": 2000.0, "r_out": 3100.0, "h": 155.0, "freq": 0.0011, "seed": 2.1},
        {"r_in": 2900.0, "r_out": 4600.0, "h": 295.0, "freq": 0.00075, "seed": 7.4},
        {"r_in": 4400.0, "r_out": 6800.0, "h": 440.0, "freq": 0.00055, "seed": 13.8},
    ],
}


def _h2(x: float, z: float) -> float:
    s = math.sin(x * 127.1 + z * 311.7) * 43758.5453123
    return s - math.floor(s)


def _vnoise(x: float, z: float) -> float:
    ix = math.floor(x)
    iz = math.floor(z)
    fx = x - ix
    fz = z - iz
    fx = fx * fx * (3.0 - 2.0 * fx)
    fz = fz * fz * (3.0 - 2.0 * fz)
    a = _h2(ix, iz)
    b = _h2(ix + 1.0, iz)
    c = _h2(ix, iz + 1.0)
    d = _h2(ix + 1.0, iz + 1.0)
    return (a + (b - a) * fx) + ((c + (d - c) * fx) - (a + (b - a) * fx)) * fz


def _ridged_fbm(x: float, z: float, octs: int = 4) -> float:
    total = 0.0
    amp = 0.55
    freq = 1.0
    for _ in range(octs):
        n = _vnoise(x * freq, z * freq)
        ridge = 1.0 - abs(n * 2.0 - 1.0)
        total += ridge * ridge * amp
        freq *= 2.12
        amp *= 0.48
    return total


def _rotate_yxz(lx: float, ly: float, lz: float, pitch: float, heading: float, roll: float) -> tuple[float, float, float]:
    """Rotate local vector by Euler YXZ (heading, pitch, roll) matching Godot & Three.js."""
    cr, sr = math.cos(roll), math.sin(roll)
    cp, sp = math.cos(pitch), math.sin(pitch)
    ch, sh = math.cos(heading), math.sin(heading)
    # 1. Rz(roll)
    x1 = lx * cr - ly * sr
    y1 = lx * sr + ly * cr
    z1 = lz
    # 2. Rx(pitch)
    x2 = x1
    y2 = y1 * cp - z1 * sp
    z2 = y1 * sp + z1 * cp
    # 3. Ry(heading)
    wx = x2 * ch + z2 * sh
    wy = y2
    wz = -x2 * sh + z2 * ch
    return wx, wy, wz


@dataclass
class CollisionHit:
    category: str
    obstacle_name: str
    part: str
    hit_t: float
    impact_point: tuple[float, float, float]
    normal: tuple[float, float, float]
    safe_pos: tuple[float, float, float]


class AirportCollider:
    """Spatial-grid accelerated 3D obstacle + forest + terrain + mountain collider."""

    def __init__(self, airport_id: str) -> None:
        self.airport_id = airport_id
        self.is_hub = airport_id == "intl_hub_v1"
        self.pad_half_x = 1685.0 if self.is_hub else 585.0
        self.pad_z_min = -395.0 if self.is_hub else -295.0
        self.pad_z_max = 395.0 if self.is_hub else 295.0

        self.palette: list[tuple[str, str]] = []
        self.boxes: list[tuple[float, float, float, float, float, float, int]] = []
        self.box_grid: dict[tuple[int, int], list[int]] = {}
        self.trees: list[tuple[float, float, float, float, float, int]] = []
        self.tree_grid: dict[tuple[int, int], list[int]] = {}
        self.terrain: dict[str, Any] | None = None
        self.loaded = False

        self._load()

    def _load(self) -> None:
        base_path = COLLIDER_DIR / f"{self.airport_id}.json"
        if not base_path.exists():
            if os.environ.get("SYNCPILOT_ALLOW_NO_COLLISION") != "1":
                raise FileNotFoundError(
                    f"Missing collider file: {base_path} (set SYNCPILOT_ALLOW_NO_COLLISION=1 to fly without collision)"
                )
            print(f"[COLLISION][WARN] Flying WITHOUT collision, missing: {base_path}")
            return
        data = json.loads(base_path.read_text(encoding="utf-8"))
        pad = data.get("pad", {})
        self.pad_half_x = float(pad.get("halfX", self.pad_half_x))
        self.pad_z_min = float(pad.get("zMin", self.pad_z_min))
        self.pad_z_max = float(pad.get("zMax", self.pad_z_max))
        self.palette = [(str(c), str(l)) for c, l in data.get("palette", [])]
        self.terrain = data.get("terrain")

        for idx, b in enumerate(data.get("boxes", [])):
            x0, y0, z0, x1, y1, z1, p_idx = (
                float(b[0]), float(b[1]), float(b[2]),
                float(b[3]), float(b[4]), float(b[5]), int(b[6]),
            )
            self.boxes.append((x0, y0, z0, x1, y1, z1, p_idx))
            cx0 = int(math.floor(x0 / CELL_SIZE))
            cx1 = int(math.floor(x1 / CELL_SIZE))
            cz0 = int(math.floor(z0 / CELL_SIZE))
            cz1 = int(math.floor(z1 / CELL_SIZE))
            for cx in range(cx0, cx1 + 1):
                for cz in range(cz0, cz1 + 1):
                    self.box_grid.setdefault((cx, cz), []).append(idx)

        trees_path = COLLIDER_DIR / f"{self.airport_id}_trees.json"
        if trees_path.exists():
            tdata = json.loads(trees_path.read_text(encoding="utf-8"))
            for idx, tr in enumerate(tdata.get("trees", [])):
                tx, tz, rt, rc, th, kind = (
                    float(tr[0]), float(tr[1]), float(tr[2]),
                    float(tr[3]), float(tr[4]), int(tr[5]),
                )
                self.trees.append((tx, tz, rt, rc, th, kind))
                cx0 = int(math.floor((tx - rc) / CELL_SIZE))
                cx1 = int(math.floor((tx + rc) / CELL_SIZE))
                cz0 = int(math.floor((tz - rc) / CELL_SIZE))
                cz1 = int(math.floor((tz + rc) / CELL_SIZE))
                for cx in range(cx0, cx1 + 1):
                    for cz in range(cz0, cz1 + 1):
                        self.tree_grid.setdefault((cx, cz), []).append(idx)

        # Solid apron GSE vehicle colliders (exact World_GSE_Kit_v1.glb footprints; Gate 3 X=0 clear)
        if self.airport_id in ("modern_airport_v2", "intl_hub_v1"):
            gse_specs = [
                ("Fuel Tanker", -110.0, 28.0, -0.35, 1.43, 5.78, 3.87),
                ("Pushback Tug", -128.0, 56.0, math.pi, 1.50, 2.65, 2.12),
                ("Catering Truck", -48.0, 42.0, -0.18, 1.41, 4.64, 4.15),
                ("Belt Loader", -78.0, 34.0, 0.25, 1.04, 3.91, 3.24),
                ("Baggage Tractor Train", 88.0, 30.0, -math.pi * 0.48, 0.84, 5.70, 2.40),
                ("Passenger Bus", 48.0, 16.0, math.pi * 0.5, 1.74, 6.95, 3.65),
                ("Catering Truck", 114.0, 24.0, 0.15, 1.41, 4.64, 4.15),
                ("Fuel Tanker", 146.0, 28.0, 0.30, 1.43, 5.78, 3.87),
                ("ARFF Fire Truck", 186.0, 52.0, 0.0, 1.69, 5.61, 4.46),
            ]
            for lbl, cx, cz, yaw, hw, hl, hh in gse_specs:
                ex = hw * abs(math.cos(yaw)) + hl * abs(math.sin(yaw))
                ez = hw * abs(math.sin(yaw)) + hl * abs(math.cos(yaw))
                pid = len(self.palette)
                self.palette.append(("vehicle", lbl))
                b_idx = len(self.boxes)
                self.boxes.append((cx - ex, 0.052, cz - ez, cx + ex, 0.052 + hh, cz + ez, pid))
                for gx in range(int(math.floor((cx - ex) / CELL_SIZE)), int(math.floor((cx + ex) / CELL_SIZE)) + 1):
                    for gz in range(int(math.floor((cz - ez) / CELL_SIZE)), int(math.floor((cz + ez) / CELL_SIZE)) + 1):
                        self.box_grid.setdefault((gx, gz), []).append(b_idx)

        self.loaded = True

    def is_on_flat_pad(self, x: float, z: float) -> bool:
        return abs(x) <= self.pad_half_x and self.pad_z_min <= z <= self.pad_z_max

    def _sample_skirt_y(self, x: float, z: float) -> float:
        t = self.terrain
        if not t:
            return 0.0
        xmin, xmax = float(t["xMin"]), float(t["xMax"])
        zmin, zmax = float(t["zMin"]), float(t["zMax"])
        if x < xmin or x > xmax or z < zmin or z > zmax:
            return 0.0
        n = int(t["n"])
        u = (x - xmin) / max(xmax - xmin, 1.0) * (n - 1)
        v = (z - zmin) / max(zmax - zmin, 1.0) * (n - 1)
        ix = min(n - 2, max(0, int(u)))
        iz = min(n - 2, max(0, int(v)))
        fu = u - ix
        fv = v - iz
        hs = t["heights"]
        h00 = hs[iz * n + ix]
        h10 = hs[iz * n + ix + 1]
        h01 = hs[(iz + 1) * n + ix]
        h11 = hs[(iz + 1) * n + ix + 1]
        h0 = h00 + (h10 - h00) * fu
        h1 = h01 + (h11 - h01) * fu
        sy = h0 + (h1 - h0) * fv
        if self.is_hub:
            x_coast = 11900.0 + 420.0 * math.sin(z * 0.00048) + 210.0 * math.cos(z * 0.0011)
            if abs(z - 1800.0) < 1200.0:
                x_coast = max(x_coast, 11750.0)
            edge_d = min(min(x_coast - x, x + 12300.0), min(12300.0 - z, z + 12300.0))
            if edge_d < 1800.0:
                te_s = max(0.0, min(1.0, edge_d / 1800.0))
                sy = -2.0 + (sy + 2.0) * (te_s * te_s * (3.0 - 2.0 * te_s))
        return sy

    def _sample_mountain_y(self, x: float, z: float) -> float:
        r = math.hypot(x, z)
        layers = _MOUNTAIN_LAYERS[self.is_hub]
        if r < layers[0]["r_in"] or r > layers[-1]["r_out"]:
            return 0.0
        ang = math.atan2(z, x)
        valley = 0.38 + 0.62 * (abs(math.sin(ang)) ** 0.75)
        river_cut = 1.0
        if self.is_hub and abs(x) > 1500.0:
            dz_r = abs(z - 1900.0)
            if dz_r < 1250.0:
                tr = max(0.0, min(1.0, (dz_r - 420.0) / 830.0))
                river_cut = tr * tr * (3.0 - 2.0 * tr)
        east_cut = 1.0
        if self.is_hub and x > 2600.0:
            dir_e = x / max(r, 1.0)
            if dir_e > 0.25:
                te = max(0.0, min(1.0, (dir_e - 0.25) / 0.45))
                east_cut = 1.0 - te * te * (3.0 - 2.0 * te)
        best = 0.0
        for L in layers:
            r_in, r_out = L["r_in"], L["r_out"]
            if r_in <= r <= r_out:
                u = (r - r_in) / (r_out - r_in)
                bell = math.sin(u * math.pi)
                freq, seed_off = L["freq"], L["seed"]
                n_macro = _ridged_fbm(x * freq + seed_off, z * freq - seed_off, 5)
                n_spur = _ridged_fbm(x * freq * 2.4 - seed_off * 1.7, z * freq * 2.4 + seed_off * 1.1, 3)
                n = max(0.0, min(1.15, n_macro * 0.78 + n_spur * 0.30))
                h = (L["h"] * (0.20 + 0.96 * n) * (bell ** 0.78) * valley * river_cut * east_cut) - 6.0
                if h > best:
                    best = h
        return best

    def terrain_height(self, x: float, z: float) -> tuple[float, str]:
        if self.is_on_flat_pad(x, z):
            return 0.0, "ground"
        sy = self._sample_skirt_y(x, z)
        my = self._sample_mountain_y(x, z)
        if my > sy and my > 1.5:
            return my, "mountain"
        return sy, "terrain"

    def _test_sphere_aabb(
        self, sx: float, sy: float, sz: float, sr: float,
        b: tuple[float, float, float, float, float, float, int],
    ) -> tuple[float, float, float] | None:
        x0, y0, z0, x1, y1, z1, _ = b
        cx = x0 if sx < x0 else (x1 if sx > x1 else sx)
        cy = y0 if sy < y0 else (y1 if sy > y1 else sy)
        cz = z0 if sz < z0 else (z1 if sz > z1 else sz)
        dx, dy, dz = sx - cx, sy - cy, sz - cz
        d2 = dx * dx + dy * dy + dz * dz
        if d2 > sr * sr:
            return None
        if d2 > 1e-8:
            inv = 1.0 / math.sqrt(d2)
            return (dx * inv, dy * inv, dz * inv)
        return (0.0, 1.0, 0.0)

    def _test_sphere_tree(
        self, sx: float, sy: float, sz: float, sr: float,
        tr: tuple[float, float, float, float, float, int],
    ) -> tuple[str, tuple[float, float, float]] | None:
        tx, tz, rt, rc, th, kind = tr
        if sy - sr > th or sy + sr < 0.0:
            return None
        dx, dz = sx - tx, sz - tz
        dist_xz = math.hypot(dx, dz)
        if dist_xz > rc + sr:
            return None
        # Solid trunk check
        trunk_h = 0.85 * th if kind == 1 else 0.48 * th
        if sy <= trunk_h + sr and dist_xz <= rt + sr:
            inv = 1.0 / max(dist_xz, 1e-4)
            return ("Pine Tree" if kind == 1 else "Broadleaf Tree", (dx * inv, 0.0, dz * inv))
        # Canopy volume check (pine = tapered cone, broadleaf = rounded ellipsoid)
        if kind == 1:
            if sy >= 0.16 * th:
                frac = min(1.0, max(0.0, (sy - 0.16 * th) / max(0.84 * th, 0.5)))
                local_r = rc * (1.0 - 0.88 * frac)
                if dist_xz <= local_r + sr:
                    inv = 1.0 / max(dist_xz, 1e-4)
                    return ("Pine Tree", (dx * inv, 0.25, dz * inv))
        else:
            cy = 0.62 * th
            ry = 0.40 * th
            nx = dist_xz / max(rc + sr, 0.1)
            ny = (sy - cy) / max(ry + sr, 0.1)
            if nx * nx + ny * ny <= 1.0:
                inv = 1.0 / max(math.hypot(dx, sy - cy, dz), 1e-4)
                return ("Broadleaf Tree", (dx * inv, (sy - cy) * inv, dz * inv))
        return None

    def check_ground_contact(
        self,
        aircraft_id: str,
        pos: tuple[float, float, float],
        pitch_rad: float,
        heading_rad: float,
        roll_rad: float,
        ground_y: float,
        gear01: float = 1.0,
    ) -> tuple[float, CollisionHit | None]:
        """
        Compute exact non-penetration floor (lowest rotated structural point) so
        NO wingtip, canopy, nose, fuselage, or vertical tail can EVER sink underground,
        and detect real non-gear ground strikes (wing/canopy/nose/belly/tailstrike).
        """
        spheres_raw = AIRCRAFT_HIT_SPHERES.get(aircraft_id, AIRCRAFT_HIT_SPHERES["da40"])
        gear_down = gear01 > 0.35
        px, py, pz = pos
        min_y_rel = 0.0
        strike_part: str | None = None
        strike_pt: tuple[float, float, float] | None = None
        strike_pen = -1e9
        for lx, ly, lz, sr, part, gear_only in spheres_raw:
            wx, wy, wz = _rotate_yxz(lx, ly, lz, pitch_rad, heading_rad, roll_rad)
            bottom_rel = wy - sr
            if not gear_only or gear_down:
                if bottom_rel < min_y_rel:
                    min_y_rel = bottom_rel
            # Non-gear structural part (or belly when gear retracted) touching ground = strike
            if not gear_only:
                pen = ground_y - (py + bottom_rel)
                if pen >= -0.02 and pen > strike_pen:
                    strike_pen = pen
                    strike_part = part
                    strike_pt = (px + wx, ground_y, pz + wz)
        min_allowed_y = ground_y - min_y_rel
        # Also detect gear-up belly scrape when fuselage drops onto runway
        if not gear_down and strike_part is None and py <= min_allowed_y + 0.08:
            strike_part = "BELLY"
            strike_pt = (px, ground_y, pz)
        if strike_part is not None and strike_pt is not None:
            safe_pos = (px, max(py, min_allowed_y), pz)
            return min_allowed_y, CollisionHit("ground_impact", "Runway / Ground", strike_part, 1.0, strike_pt, (0.0, 1.0, 0.0), safe_pos)
        return min_allowed_y, None

    def check_motion(
        self,
        aircraft_id: str,
        p_prev: tuple[float, float, float],
        p_curr: tuple[float, float, float],
        pitch_rad: float,
        heading_rad: float,
        roll_rad: float,
        gear01: float = 1.0,
        skip_terrain: bool = False,
    ) -> CollisionHit | None:
        if not self.loaded:
            return None
        spheres_raw = AIRCRAFT_HIT_SPHERES.get(aircraft_id, AIRCRAFT_HIT_SPHERES["da40"])
        gear_down = gear01 > 0.35
        # Pre-rotate local hit spheres once per step (aircraft attitude changes tiny amount inside 1 step)
        spheres: list[tuple[float, float, float, float, str]] = []
        max_reach = 0.0
        for lx, ly, lz, sr, part, gear_only in spheres_raw:
            if gear_only and not gear_down:
                continue
            wx, wy, wz = _rotate_yxz(lx, ly, lz, pitch_rad, heading_rad, roll_rad)
            spheres.append((wx, wy, wz, sr, part))
            max_reach = max(max_reach, math.hypot(wx, wz) + sr)

        x0, y0, z0 = p_prev
        x1, y1, z1 = p_curr
        dist = math.hypot(x1 - x0, y1 - y0, z1 - z0)
        # Never tunnel through thin 0.9 m perimeter fences or narrow light poles
        n_steps = max(1, min(40, int(math.ceil(dist / 0.65))))

        # Collect candidate boxes/trees along full swept corridor once
        min_x = min(x0, x1) - max_reach
        max_x = max(x0, x1) + max_reach
        min_z = min(z0, z1) - max_reach
        max_z = max(z0, z1) + max_reach
        cx0, cx1 = int(math.floor(min_x / CELL_SIZE)), int(math.floor(max_x / CELL_SIZE))
        cz0, cz1 = int(math.floor(min_z / CELL_SIZE)), int(math.floor(max_z / CELL_SIZE))

        cand_boxes: set[int] = set()
        cand_trees: set[int] = set()
        for cx in range(cx0, cx1 + 1):
            for cz in range(cz0, cz1 + 1):
                bs = self.box_grid.get((cx, cz))
                if bs:
                    cand_boxes.update(bs)
                ts = self.tree_grid.get((cx, cz))
                if ts:
                    cand_trees.update(ts)

        prev_safe = p_prev
        for s_i in range(1, n_steps + 1):
            t = s_i / n_steps
            px = x0 + (x1 - x0) * t
            py = y0 + (y1 - y0) * t
            pz = z0 + (z1 - z0) * t

            # 1. Solid GLB boxes (buildings, walls, fences, hangars, tower, poles, vehicles, jetbridges)
            if cand_boxes:
                for b_idx in cand_boxes:
                    b = self.boxes[b_idx]
                    for ox, oy, oz, sr, part in spheres:
                        sx, sy, sz = px + ox, py + oy, pz + oz
                        # Fast broad-phase Y reject
                        if sy + sr < b[1] or sy - sr > b[4]:
                            continue
                        nrm = self._test_sphere_aabb(sx, sy, sz, sr, b)
                        if nrm is not None:
                            cat, label = self.palette[b[6]]
                            return CollisionHit(cat, label, part, t, (sx, sy, sz), nrm, prev_safe)

            # 2. Exact procedural forest trees (trunks + foliage crowns)
            if cand_trees:
                for t_idx in cand_trees:
                    tr = self.trees[t_idx]
                    for ox, oy, oz, sr, part in spheres:
                        sx, sy, sz = px + ox, py + oy, pz + oz
                        res = self._test_sphere_tree(sx, sy, sz, sr, tr)
                        if res is not None:
                            label, nrm = res
                            return CollisionHit("tree", label, part, t, (sx, sy, sz), nrm, prev_safe)

            # 3. Surrounding hills & 3-layer ridged-fBm mountain range
            if not skip_terrain:
                for ox, oy, oz, sr, part in spheres:
                    sx, sy, sz = px + ox, py + oy, pz + oz
                    if self.is_on_flat_pad(sx, sz):
                        continue
                    ty, tcat = self.terrain_height(sx, sz)
                    if ty > 1.2 and sy - sr * 0.5 < ty:
                        label = "Mountain Terrain" if tcat == "mountain" else "Rising Terrain"
                        return CollisionHit(tcat, label, part, t, (sx, ty, sz), (0.0, 1.0, 0.0), prev_safe)

            prev_safe = (px, py, pz)

        return None


_CACHE: dict[str, AirportCollider] = {}


def get_airport_collider(airport_id: str) -> AirportCollider:
    if airport_id not in _CACHE:
        _CACHE[airport_id] = AirportCollider(airport_id)
    return _CACHE[airport_id]
