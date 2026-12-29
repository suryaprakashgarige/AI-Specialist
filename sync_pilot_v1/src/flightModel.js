// Real-time 6-DOF-style aerodynamic physics model (Lift, Drag, Thrust, Weight,
// stall curve, flaps, gear drag, ground reaction & coordinated turns).
// Exposes the exact same state shape so a JSBSim WebSocket bridge can drop in later.

const DEG = Math.PI / 180;
const G = 9.80665;

const AERO_PROFILES = {
  da40: {
    mass: 1150,          // kg (MTOW ~1310)
    wingArea: 13.5,      // m^2
    aspectRatio: 10.6,
    maxThrust: 3800,     // N (approx static/low-speed equivalent for 168 hp prop)
    cd0: 0.028,
    cdFlap: 0.045,
    cdGear: 0.008,       // fixed gear (always present)
    cl0: 0.25,
    clAlpha: 4.8,        // per rad
    clFlap: 0.72,
    clMax: 1.55,
    stallAoaRad: 15 * DEG,
    pitchAuthority: 1.8,
    rollAuthority: 2.6,
    yawSteerRate: 0.9,
    brakeDecel: 7.5,     // m/s^2
    rollingMu: 0.025,
    groundPitchLimit: 12 * DEG,
  },
  a320: {
    mass: 64000,         // kg (typical landing/takeoff weight)
    wingArea: 122.6,     // m^2
    aspectRatio: 10.3,
    maxThrust: 235000,   // N (2x LEAP-1A)
    cd0: 0.022,
    cdFlap: 0.065,
    cdGear: 0.018,
    cl0: 0.22,
    clAlpha: 5.0,
    clFlap: 0.95,
    clMax: 1.75,
    stallAoaRad: 16 * DEG,
    pitchAuthority: 1.15,
    rollAuthority: 1.75,
    yawSteerRate: 0.55,
    brakeDecel: 6.2,
    rollingMu: 0.02,
    groundPitchLimit: 10 * DEG,
  },
  a320neo: {
    mass: 64000,         // kg (typical landing/takeoff weight)
    wingArea: 122.6,     // m^2
    aspectRatio: 10.3,
    maxThrust: 241000,   // N (2x LEAP-1A26)
    cd0: 0.021,
    cdFlap: 0.065,
    cdGear: 0.018,
    cl0: 0.22,
    clAlpha: 5.0,
    clFlap: 0.95,
    clMax: 1.75,
    stallAoaRad: 16 * DEG,
    pitchAuthority: 1.15,
    rollAuthority: 1.75,
    yawSteerRate: 0.55,
    brakeDecel: 6.2,
    rollingMu: 0.02,
    groundPitchLimit: 10 * DEG,
  },
  f16: {
    mass: 11800,         // kg (combat clean F-16C Block 50)
    wingArea: 27.88,     // m^2 (NASA TP-1538)
    aspectRatio: 3.2,
    maxThrust: 129400,   // N (GE F110-GE-129 full afterburner)
    cd0: 0.020,
    cdFlap: 0.045,
    cdGear: 0.022,
    cl0: 0.08,
    clAlpha: 3.9,
    clFlap: 0.55,
    clMax: 1.65,
    stallAoaRad: 25 * DEG,
    pitchAuthority: 2.6,
    rollAuthority: 4.5,
    yawSteerRate: 1.15,
    brakeDecel: 9.5,
    rollingMu: 0.02,
    groundPitchLimit: 12 * DEG,
  },
};

function clamp(v, min, max) {
  return Math.max(min, Math.min(max, v));
}

export class FlightModel {
  constructor() {
    this.keys = new Set();
    this.state = this.createEmptyState();
    this.spec = null;
    this.aero = AERO_PROFILES.da40;
    this.flapStep = 0; // 0, 15, 30, 40 deg
    this.gearTarget = 1; // 1 = down, 0 = up
    this.override = null;
    this.collider = null;
    this.crashed = false;
    this.crashInfo = null;

    // Velocity & angular rates
    this.vx = 0;
    this.vy = 0;
    this.vz = 0;
    this.pitchRate = 0;
    this.rollRate = 0;
  }

  createEmptyState() {
    return {
      x: 0,
      y: 2,
      z: 0,
      headingRad: 0,
      pitchRad: 0,
      rollRad: 0,
      speedMps: 0,
      groundSpeedMps: 0,
      verticalSpeedFpm: 0,
      aoaDeg: 0,
      onGround: true,
      throttle01: 0,
      pitchCmd: 0,
      rollCmd: 0,
      yawCmd: 0,
      aileronLeftRad: 0,
      aileronRightRad: 0,
      elevatorRad: 0,
      rudderRad: 0,
      flapDeg: 0,
      flapRad: 0,
      gear01: 1,
      propRpm: 600,
    };
  }

  reset(spec, spawn) {
    this.spec = spec;
    this.aero = AERO_PROFILES[spec.id] || AERO_PROFILES.da40;
    const flapSteps = [0, 15, 30, 40];
    const initFlap = spawn.airborne ? (spec.approachFlapDeg ?? 15) : 0;
    const stepIdx = flapSteps.indexOf(initFlap);
    this.flapStep = stepIdx >= 0 ? stepIdx : 0;
    this.gearTarget = 1;
    const headingRad = -(spawn.headingDeg * DEG);
    const speed = spawn.speedMps || 0;

    this.vx = -Math.sin(headingRad) * speed;
    this.vz = -Math.cos(headingRad) * speed;
    this.vy = 0;
    this.pitchRate = 0;
    this.rollRate = 0;
    this.crashed = false;
    this.crashInfo = null;
    this.lastGroundY = spawn.groundY ?? 0.105;

    this.state = {
      ...this.createEmptyState(),
      x: spawn.x,
      y: spawn.groundY + spec.gearHeightM + (spawn.altOffset || 0),
      z: spawn.z,
      headingRad,
      pitchRad: spawn.airborne ? 2.5 * DEG : 0,
      speedMps: speed,
      groundSpeedMps: spawn.airborne ? 0 : speed,
      onGround: !spawn.airborne,
      throttle01: spawn.airborne ? 0.58 : 0.0,
      flapDeg: initFlap,
      flapRad: initFlap * DEG,
      gear01: 1,
      propRpm: spawn.airborne ? spec.idleRpm + 0.58 * (spec.maxRpm - spec.idleRpm) : spec.idleRpm,
    };
  }

  cycleFlaps() {
    const steps = [0, 15, 30, 40];
    this.flapStep = (this.flapStep + 1) % steps.length;
    this.state.flapDeg = steps[this.flapStep];
    this.state.flapRad = this.state.flapDeg * DEG;
  }

  toggleGear() {
    if (!this.spec || !this.spec.hasRetractableGear) return;
    this.gearTarget = this.gearTarget > 0.5 ? 0 : 1;
  }

  step(dt) {
    if (!this.spec) return this.state;
    const s = this.state;
    if (this.crashed) return s;
    const sp = this.spec;
    const a = this.aero;
    const h = Math.min(dt, 0.04); // stability clamp
    const prevPos = [s.x, s.y, s.z];

    // --- Pilot inputs ---
    if (this.keys.has('KeyE')) s.throttle01 = Math.min(1, s.throttle01 + h * 0.55);
    if (this.keys.has('KeyQ')) s.throttle01 = Math.max(0, s.throttle01 - h * 0.55);

    const pitchIn =
      (this.keys.has('KeyS') || this.keys.has('ArrowDown') ? 1 : 0) -
      (this.keys.has('KeyW') || this.keys.has('ArrowUp') ? 1 : 0);
    const rollIn =
      (this.keys.has('KeyD') || this.keys.has('ArrowRight') ? 1 : 0) -
      (this.keys.has('KeyA') || this.keys.has('ArrowLeft') ? 1 : 0);
    const brake = this.keys.has('Space');
    const leftBrake = brake || this.keys.has('KeyZ') ? 1 : 0;
    const rightBrake = brake || this.keys.has('KeyX') ? 1 : 0;
    const yawIn =
      (this.keys.has('Period') ? 1 : 0) -
      (this.keys.has('Comma') ? 1 : 0);

    s.pitchCmd += (pitchIn - s.pitchCmd) * Math.min(1, h * 9);
    s.rollCmd += (rollIn - s.rollCmd) * Math.min(1, h * 9);
    s.yawCmd = yawIn !== 0 ? yawIn : (s.onGround ? rollIn : 0);

    // --- Forward/horizontal speed & flight-path angle ---
    const groundFloor = (this.lastGroundY ?? 0.105) + sp.gearHeightM;
    const altM = Math.max(0, s.y - groundFloor);
    const rho = 1.225 * Math.exp(-altM / 8500);

    const fwdX = -Math.sin(s.headingRad);
    const fwdZ = -Math.cos(s.headingRad);
    const horizSpeed = Math.hypot(this.vx, this.vz);
    const totalSpeed = Math.hypot(horizSpeed, this.vy);
    const gamma = totalSpeed > 1 ? Math.atan2(this.vy, Math.max(horizSpeed, 0.1)) : 0;

    // --- Angular dynamics (pitch, roll, coordinated yaw) ---
    const airAuth = clamp(totalSpeed / (sp.stallSpeedMps * 0.85), 0.08, 1.35);

    if (s.onGround) {
      // Rotation on runway only once moving fast enough
      const rotAuth = clamp(horizSpeed / (sp.stallSpeedMps * 0.72), 0, 1);
      const targetPitch = Math.max(0, s.pitchCmd) * a.groundPitchLimit * rotAuth;
      this.pitchRate = (targetPitch - s.pitchRad) * 3.5;
      s.pitchRad = clamp(s.pitchRad + this.pitchRate * h, -2 * DEG, a.groundPitchLimit);

      // Wings level on ground
      s.rollRad *= Math.max(0, 1 - h * 7);
      this.rollRate = 0;

      // Nosewheel steering + differential toe brakes
      const steerFactor = clamp(horizSpeed / 12, 0, 1) * (1 - clamp((horizSpeed - 45) / 60, 0, 0.6));
      const diffBrake = rightBrake - leftBrake;
      s.headingRad -= (s.yawCmd + diffBrake * 0.65) * steerFactor * a.yawSteerRate * h;
    } else {
      // Pitch rate with aerodynamic damping
      const targetPitchRate = s.pitchCmd * a.pitchAuthority * airAuth;
      this.pitchRate += (targetPitchRate - this.pitchRate) * Math.min(1, h * 5.5);
      s.pitchRad = clamp(s.pitchRad + this.pitchRate * h, -38 * DEG, 38 * DEG);

      // Roll rate with damping
      const targetRollRate = -s.rollCmd * a.rollAuthority * airAuth;
      this.rollRate += (targetRollRate - this.rollRate) * Math.min(1, h * 6.0);
      s.rollRad = clamp(s.rollRad + this.rollRate * h, -62 * DEG, 62 * DEG);

      // Coordinated turn from bank angle: omega = g * tan(phi) / V
      const turnRate = (G * Math.tan(s.rollRad)) / Math.max(horizSpeed, 18);
      s.headingRad += clamp(turnRate, -0.75, 0.75) * h;
    }

    // --- Aerodynamic forces ---
    const aoa = s.onGround ? s.pitchRad : s.pitchRad - gamma;
    const flapFrac = s.flapDeg / 40;
    const gearDragFactor = sp.hasRetractableGear ? s.gear01 : 1.0;

    let cl = a.cl0 + a.clAlpha * aoa + a.clFlap * flapFrac;
    // Soft stall drop-off above stallAoaRad
    if (aoa > a.stallAoaRad) {
      const over = aoa - a.stallAoaRad;
      cl = a.clMax * Math.max(0.35, 1 - over * 2.8);
    }
    cl = clamp(cl, -0.65, a.clMax + a.clFlap * flapFrac * 0.4);

    // Induced drag: CL^2 / (pi * e * AR)
    const e = 0.82;
    const cdInduced = (cl * cl) / (Math.PI * e * a.aspectRatio);
    const cd = a.cd0 + a.cdFlap * flapFrac + a.cdGear * gearDragFactor + cdInduced;

    const q = 0.5 * rho * totalSpeed * totalSpeed;
    const lift = q * a.wingArea * cl;
    const drag = q * a.wingArea * cd;
    const thrust = s.throttle01 * a.maxThrust * (rho / 1.225);
    const weight = a.mass * G;

    // Net acceleration along heading (horizontal) and vertical
    const cosBank = Math.cos(s.rollRad);
    const liftVert = lift * cosBank * Math.cos(gamma);
    const netVertForce = liftVert - weight - drag * Math.sin(gamma) + thrust * Math.sin(s.pitchRad);

    let netFwdForce = thrust * Math.cos(s.pitchRad) - drag * Math.cos(gamma) - lift * cosBank * Math.sin(gamma);
    if (s.onGround) {
      const normalForce = Math.max(0, weight - liftVert);
      const rollRes = normalForce * a.rollingMu;
      const avgBrake = 0.5 * (leftBrake + rightBrake);
      const brakeForce = avgBrake * a.mass * a.brakeDecel;
      if (horizSpeed > 0.05) {
        netFwdForce -= rollRes + brakeForce;
      } else if (netFwdForce < rollRes + brakeForce) {
        netFwdForce = 0;
      }
    }

    const fwdAccel = netFwdForce / a.mass;
    const newHorizSpeed = clamp(horizSpeed + fwdAccel * h, 0, sp.maxSpeedMps);
    const vertAccel = netVertForce / a.mass;

    // Align horizontal velocity with heading (nosewheel / weathercock stability)
    this.vx = fwdX * newHorizSpeed;
    this.vz = fwdZ * newHorizSpeed;

    if (s.onGround) {
      if (liftVert > weight * 1.02 && newHorizSpeed > sp.stallSpeedMps * 0.78) {
        s.onGround = false;
        this.vy = Math.max(0.8, vertAccel * h);
      } else {
        this.vy = 0;
        s.y = groundFloor;
      }
    } else {
      this.vy = clamp(this.vy + vertAccel * h, -28, 28);
      s.y += this.vy * h;
      if (s.y <= groundFloor) {
        s.y = groundFloor;
        s.onGround = true;
        this.vy = 0;
        s.pitchRad *= 0.25;
        s.rollRad = 0;
      }
    }

    // Position integration
    s.x += this.vx * h;
    s.z += this.vz * h;

    // 3D solid obstacle, forest, terrain & ground non-penetration check (offline mode)
    if (this.collider && !(this.override && this.override.enabled)) {
      const gr = this.collider.checkGroundContact(sp.id, [s.x, s.y, s.z], s.pitchRad, s.headingRad, s.rollRad, this.lastGroundY, s.gear01);
      if (s.y < gr.minY) s.y = gr.minY;
      let hit = this.collider.loaded
        ? this.collider.checkMotion(sp.id, prevPos, [s.x, s.y, s.z], s.pitchRad, s.headingRad, s.rollRad, s.gear01)
        : null;
      if (!hit && gr.hit) hit = gr.hit;
      if (hit) {
        const impactKt = Math.hypot(newHorizSpeed, this.vy) * 1.94384;
        [s.x, s.y, s.z] = [hit.safePos[0], Math.max(hit.safePos[1], gr.minY), hit.safePos[2]];
        this.vx = 0;
        this.vy = 0;
        this.vz = 0;
        s.speedMps = 0;
        s.groundSpeedMps = 0;
        s.verticalSpeedFpm = 0;
        s.propRpm = 0;
        s.throttle01 = 0;
        s.onGround = true;
        s.activeFault = 'crash_press_R';
        this.crashed = true;
        this.crashInfo = {
          rating: 'CRASH',
          crashCause: hit.category,
          hitObstacle: hit.obstacleName,
          hitPart: hit.part,
          impactSpeedKts: Math.round(impactKt * 10) / 10,
          impactPoint: hit.impactPoint,
        };
        s.lastLanding = this.crashInfo;
        return s;
      }
    }

    // Derived telemetry
    s.speedMps = Math.hypot(newHorizSpeed, this.vy);
    s.groundSpeedMps = s.onGround ? newHorizSpeed : 0;
    s.verticalSpeedFpm = this.vy * 196.85;
    s.aoaDeg = aoa / DEG;

    // Landing gear animation
    const gearRate = h * 0.45;
    if (Math.abs(s.gear01 - this.gearTarget) < gearRate) {
      s.gear01 = this.gearTarget;
    } else {
      s.gear01 += Math.sign(this.gearTarget - s.gear01) * gearRate;
    }

    // RPM / N1
    const targetRpm = sp.idleRpm + s.throttle01 * (sp.maxRpm - sp.idleRpm);
    s.propRpm += (targetRpm - s.propRpm) * Math.min(1, h * 3.2);

    // Control surface deflections
    s.aileronLeftRad = s.rollCmd * 0.35;
    s.aileronRightRad = -s.rollCmd * 0.35;
    s.elevatorRad = -s.pitchCmd * 0.35;
    s.rudderRad = -s.yawCmd * 0.32;

    if (this.override && this.override.enabled) {
      const o = this.override;
      return {
        ...s,
        aileronLeftRad: o.aileronDeg * DEG,
        aileronRightRad: -o.aileronDeg * DEG,
        elevatorRad: o.elevatorDeg * DEG,
        rudderRad: o.rudderDeg * DEG,
        flapRad: o.flapDeg * DEG,
        gear01: o.gearPct / 100,
        propRpm: (o.rpmPct / 100) * sp.maxRpm,
      };
    }

    return s;
  }
}
