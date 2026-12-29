// Exact browser-side mirror of sim_core/world_collision.py.
// Loads /world_colliders/{airportId}.json + *_trees.json generated from the
// actual airport GLBs and Godot's WorldEnhancer forest MultiMeshes.

const CELL_SIZE = 40.0;

const HIT_SPHERES = {
  da40: [
    [0.0, 0.05, -2.50, 0.48, 'NOSE', false],
    [0.0, 0.25, -0.45, 0.65, 'FUSELAGE', false],
    [0.0, 0.12, 2.30, 0.42, 'TAILBOOM', false],
    [0.0, 0.85, 5.05, 0.32, 'TAIL', false],
    [-2.8, 0.05, 0.10, 0.38, 'WING_L', false],
    [-5.75, 0.18, 0.25, 0.28, 'WING_L', false],
    [2.8, 0.05, 0.10, 0.38, 'WING_R', false],
    [5.75, 0.18, 0.25, 0.28, 'WING_R', false],
    [0.0, -0.82, -1.65, 0.20, 'GEAR', true],
    [-1.25, -0.82, 0.25, 0.22, 'GEAR', true],
    [1.25, -0.82, 0.25, 0.22, 'GEAR', true],
  ],
  a320: [
    [0.0, -0.45, -17.3, 1.55, 'NOSE', false],
    [0.0, -0.35, -11.5, 1.95, 'FUSELAGE', false],
    [0.0, -0.35, -3.5, 2.00, 'FUSELAGE', false],
    [0.0, -0.25, 5.5, 1.95, 'FUSELAGE', false],
    [0.0, 0.40, 14.5, 1.35, 'FUSELAGE', false],
    [0.0, 7.20, 17.6, 0.70, 'TAIL', false],
    [0.0, 3.80, 17.2, 0.65, 'TAIL', false],
    [-5.80, -1.65, -4.6, 1.05, 'ENGINE_L', false],
    [5.80, -1.65, -4.6, 1.05, 'ENGINE_R', false],
    [-6.2, -0.60, -2.0, 0.75, 'WING_L', false],
    [-11.8, -0.10, 1.5, 0.60, 'WING_L', false],
    [-17.4, 0.55, 4.9, 0.45, 'WING_L', false],
    [6.2, -0.60, -2.0, 0.75, 'WING_R', false],
    [11.8, -0.10, 1.5, 0.60, 'WING_R', false],
    [17.4, 0.55, 4.9, 0.45, 'WING_R', false],
    [0.0, -3.65, -12.6, 0.40, 'GEAR', true],
    [-3.8, -3.65, -0.9, 0.45, 'GEAR', true],
    [3.8, -3.65, -0.9, 0.45, 'GEAR', true],
  ],
  f16: [
    [0.0, 1.56, -7.20, 0.34, 'NOSE', false],
    [0.0, 1.50, -4.70, 0.55, 'FUSELAGE', false],
    [0.0, 2.38, -3.20, 0.42, 'CANOPY', false],
    [0.0, 1.55, 0.00, 0.78, 'FUSELAGE', false],
    [0.0, 1.58, 4.20, 0.68, 'FUSELAGE', false],
    [0.0, 1.58, 7.15, 0.48, 'TAIL', false],
    [0.0, 4.80, 5.70, 0.32, 'TAIL', false],
    [-2.55, 1.58, 0.90, 0.36, 'WING_L', false],
    [-4.68, 1.60, 2.65, 0.28, 'WING_L', false],
    [2.55, 1.58, 0.90, 0.36, 'WING_R', false],
    [4.68, 1.60, 2.65, 0.28, 'WING_R', false],
    [0.0, 0.28, -1.72, 0.22, 'GEAR', true],
    [-1.18, 0.36, 2.28, 0.30, 'GEAR', true],
    [1.18, 0.36, 2.28, 0.30, 'GEAR', true],
  ],
};

function rotateYXZ(lx, ly, lz, pitch, heading, roll) {
  const cr = Math.cos(roll), sr = Math.sin(roll);
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  const ch = Math.cos(heading), sh = Math.sin(heading);
  const x1 = lx * cr - ly * sr;
  const y1 = lx * sr + ly * cr;
  const z1 = lz;
  const x2 = x1;
  const y2 = y1 * cp - z1 * sp;
  const z2 = y1 * sp + z1 * cp;
  return [x2 * ch + z2 * sh, y2, -x2 * sh + z2 * ch];
}

export class WorldCollider {
  constructor() {
    this.loaded = false;
    this.airportId = '';
    this.pad = { halfX: 585, zMin: -295, zMax: 295 };
    this.palette = [];
    this.boxes = [];
    this.boxGrid = new Map();
    this.trees = [];
    this.treeGrid = new Map();
    this.terrain = null;
  }

  async loadAirport(airportId) {
    this.loaded = false;
    this.airportId = airportId;
    this.boxGrid.clear();
    this.treeGrid.clear();
    try {
      const [baseRes, treeRes] = await Promise.all([
        fetch(`/world_colliders/${airportId}.json`),
        fetch(`/world_colliders/${airportId}_trees.json`).catch(() => null),
      ]);
      if (!baseRes.ok) return false;
      const data = await baseRes.json();
      this.pad = data.pad || this.pad;
      this.palette = data.palette || [];
      this.boxes = data.boxes || [];
      this.terrain = data.terrain || null;
      for (let i = 0; i < this.boxes.length; i++) {
        const b = this.boxes[i];
        const cx0 = Math.floor(b[0] / CELL_SIZE), cx1 = Math.floor(b[3] / CELL_SIZE);
        const cz0 = Math.floor(b[2] / CELL_SIZE), cz1 = Math.floor(b[5] / CELL_SIZE);
        for (let cx = cx0; cx <= cx1; cx++) {
          for (let cz = cz0; cz <= cz1; cz++) {
            const k = `${cx},${cz}`;
            if (!this.boxGrid.has(k)) this.boxGrid.set(k, []);
            this.boxGrid.get(k).push(i);
          }
        }
      }
      if (treeRes && treeRes.ok) {
        const td = await treeRes.json();
        this.trees = td.trees || [];
        for (let i = 0; i < this.trees.length; i++) {
          const [tx, tz, , rc] = this.trees[i];
          const cx0 = Math.floor((tx - rc) / CELL_SIZE), cx1 = Math.floor((tx + rc) / CELL_SIZE);
          const cz0 = Math.floor((tz - rc) / CELL_SIZE), cz1 = Math.floor((tz + rc) / CELL_SIZE);
          for (let cx = cx0; cx <= cx1; cx++) {
            for (let cz = cz0; cz <= cz1; cz++) {
              const k = `${cx},${cz}`;
              if (!this.treeGrid.has(k)) this.treeGrid.set(k, []);
              this.treeGrid.get(k).push(i);
            }
          }
        }
      }
      this.loaded = true;
      return true;
    } catch {
      return false;
    }
  }

  sampleSkirtY(x, z) {
    const t = this.terrain;
    if (!t) return 0;
    if (x < t.xMin || x > t.xMax || z < t.zMin || z > t.zMax) return 0;
    const n = t.n;
    const u = ((x - t.xMin) / Math.max(t.xMax - t.xMin, 1)) * (n - 1);
    const v = ((z - t.zMin) / Math.max(t.zMax - t.zMin, 1)) * (n - 1);
    const ix = Math.min(n - 2, Math.max(0, Math.floor(u)));
    const iz = Math.min(n - 2, Math.max(0, Math.floor(v)));
    const fu = u - ix, fv = v - iz;
    const hs = t.heights;
    const h0 = hs[iz * n + ix] + (hs[iz * n + ix + 1] - hs[iz * n + ix]) * fu;
    const h1 = hs[(iz + 1) * n + ix] + (hs[(iz + 1) * n + ix + 1] - hs[(iz + 1) * n + ix]) * fu;
    return h0 + (h1 - h0) * fv;
  }

  checkGroundContact(acId, pos, pitchRad, headingRad, rollRad, groundY, gear01 = 1.0) {
    const raw = HIT_SPHERES[acId === 'a320neo' ? 'a320' : acId] || HIT_SPHERES.da40;
    const gearDown = gear01 > 0.35;
    const [px, py, pz] = pos;
    let minYRel = 0;
    let strikePart = null;
    let strikePt = null;
    let strikePen = -1e9;
    for (const [lx, ly, lz, sr, part, gearOnly] of raw) {
      const [wx, wy, wz] = rotateYXZ(lx, ly, lz, pitchRad, headingRad, rollRad);
      const bottomRel = wy - sr;
      if (!gearOnly || gearDown) {
        if (bottomRel < minYRel) minYRel = bottomRel;
      }
      if (!gearOnly) {
        const pen = groundY - (py + bottomRel);
        if (pen >= -0.02 && pen > strikePen) {
          strikePen = pen;
          strikePart = part;
          strikePt = [px + wx, groundY, pz + wz];
        }
      }
    }
    const minAllowedY = groundY - minYRel;
    if (!gearDown && !strikePart && py <= minAllowedY + 0.08) {
      strikePart = 'BELLY';
      strikePt = [px, groundY, pz];
    }
    return {
      minY: minAllowedY,
      hit: strikePart
        ? { category: 'GROUND_IMPACT', obstacleName: 'Runway / Ground', part: strikePart, impactPoint: strikePt, safePos: [px, Math.max(py, minAllowedY), pz] }
        : null,
    };
  }

  checkMotion(acId, pPrev, pCurr, pitchRad, headingRad, rollRad, gear01 = 1.0) {
    if (!this.loaded) return null;
    const raw = HIT_SPHERES[acId === 'a320neo' ? 'a320' : acId] || HIT_SPHERES.da40;
    const gearDown = gear01 > 0.35;
    const spheres = [];
    let maxReach = 0;
    for (const [lx, ly, lz, sr, part, gearOnly] of raw) {
      if (gearOnly && !gearDown) continue;
      const [wx, wy, wz] = rotateYXZ(lx, ly, lz, pitchRad, headingRad, rollRad);
      spheres.push([wx, wy, wz, sr, part]);
      maxReach = Math.max(maxReach, Math.hypot(wx, wz) + sr);
    }
    const [x0, y0, z0] = pPrev;
    const [x1, y1, z1] = pCurr;
    const dist = Math.hypot(x1 - x0, y1 - y0, z1 - z0);
    const nSteps = Math.max(1, Math.min(40, Math.ceil(dist / 0.65)));
    const cx0 = Math.floor((Math.min(x0, x1) - maxReach) / CELL_SIZE);
    const cx1 = Math.floor((Math.max(x0, x1) + maxReach) / CELL_SIZE);
    const cz0 = Math.floor((Math.min(z0, z1) - maxReach) / CELL_SIZE);
    const cz1 = Math.floor((Math.max(z0, z1) + maxReach) / CELL_SIZE);
    const candBoxes = new Set();
    const candTrees = new Set();
    for (let cx = cx0; cx <= cx1; cx++) {
      for (let cz = cz0; cz <= cz1; cz++) {
        const k = `${cx},${cz}`;
        const bs = this.boxGrid.get(k);
        if (bs) for (const i of bs) candBoxes.add(i);
        const ts = this.treeGrid.get(k);
        if (ts) for (const i of ts) candTrees.add(i);
      }
    }
    let safePos = pPrev;
    for (let s = 1; s <= nSteps; s++) {
      const t = s / nSteps;
      const px = x0 + (x1 - x0) * t;
      const py = y0 + (y1 - y0) * t;
      const pz = z0 + (z1 - z0) * t;
      for (const bi of candBoxes) {
        const b = this.boxes[bi];
        for (const [ox, oy, oz, sr, part] of spheres) {
          const sx = px + ox, sy = py + oy, sz = pz + oz;
          if (sy + sr < b[1] || sy - sr > b[4]) continue;
          const cx = Math.max(b[0], Math.min(b[3], sx));
          const cy = Math.max(b[1], Math.min(b[4], sy));
          const cz = Math.max(b[2], Math.min(b[5], sz));
          const dx = sx - cx, dy = sy - cy, dz = sz - cz;
          if (dx * dx + dy * dy + dz * dz <= sr * sr) {
            const [cat, label] = this.palette[b[6]];
            return { category: cat.toUpperCase(), obstacleName: label, part, impactPoint: [sx, sy, sz], safePos };
          }
        }
      }
      for (const ti of candTrees) {
        const [tx, tz, rt, rc, th, kind] = this.trees[ti];
        for (const [ox, oy, oz, sr, part] of spheres) {
          const sx = px + ox, sy = py + oy, sz = pz + oz;
          if (sy - sr > th || sy + sr < 0) continue;
          const dxz = Math.hypot(sx - tx, sz - tz);
          if (dxz > rc + sr) continue;
          const trunkH = th * (kind === 1 ? 0.85 : 0.48);
          let hit = false;
          if (sy <= trunkH + sr && dxz <= rt + sr) hit = true;
          else if (kind === 1 && sy >= 0.16 * th) {
            const frac = Math.min(1, Math.max(0, (sy - 0.16 * th) / Math.max(0.84 * th, 0.5)));
            if (dxz <= rc * (1 - 0.88 * frac) + sr) hit = true;
          } else if (kind === 0) {
            const nx = dxz / Math.max(rc + sr, 0.1);
            const ny = (sy - 0.62 * th) / Math.max(0.40 * th + sr, 0.1);
            if (nx * nx + ny * ny <= 1) hit = true;
          }
          if (hit) {
            return {
              category: 'TREE',
              obstacleName: kind === 1 ? 'Pine Tree' : 'Broadleaf Tree',
              part,
              impactPoint: [sx, sy, sz],
              safePos,
            };
          }
        }
      }
      for (const [ox, oy, oz, sr, part] of spheres) {
        const sx = px + ox, sy = py + oy, sz = pz + oz;
        if (Math.abs(sx) <= this.pad.halfX && sz >= this.pad.zMin && sz <= this.pad.zMax) continue;
        const ty = this.sampleSkirtY(sx, sz);
        if (ty > 1.2 && sy - sr * 0.5 < ty) {
          return { category: 'TERRAIN', obstacleName: 'Rising Terrain', part, impactPoint: [sx, ty, sz], safePos };
        }
      }
      safePos = [px, py, pz];
    }
    return null;
  }
}
