import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';

const dracoLoader = new DRACOLoader();
dracoLoader.setDecoderPath('/draco/');

const loader = new GLTFLoader();
loader.setDRACOLoader(dracoLoader);

function enableShadows(root) {
  root.traverse((obj) => {
    if (obj.isMesh) {
      obj.castShadow = true;
      obj.receiveShadow = true;
    }
  });
}

export async function loadAircraftRig(spec, onProgress) {
  const gltf = await new Promise((resolve, reject) => {
    loader.load(
      spec.url,
      resolve,
      (evt) => {
        if (onProgress && evt.total) onProgress(evt.loaded / evt.total);
      },
      reject
    );
  });

  const ac = gltf.scene;
  enableShadows(ac);

  const get = (name) => ac.getObjectByName(name) || null;

  if (spec.id === 'da40') {
    for (const gname of ['canopy_glass', 'Canopy_RearWindows_Glass']) {
      const g = get(gname);
      if (g && g.material) {
        g.material.side = THREE.DoubleSide;
        g.material.depthWrite = false;
      }
    }

    const rig = {
      id: 'da40',
      root: ac,
      propellerHub: get('propeller_hub'),
      aileronL: get('aileron_L'),
      aileronR: get('aileron_R'),
      flapL: get('flap_L'),
      flapR: get('flap_R'),
      elevator: get('elevator'),
      rudder: get('rudder'),
      wheelNose: get('wheel_nose'),
      wheelMainL: get('wheel_main_L'),
      wheelMainR: get('wheel_main_R'),
      stick: get('control_stick'),
      stickCopilot: get('control_stick_copilot'),
      throttle: get('throttle_lever'),
      update(s, dt) {
        if (this.propellerHub) {
          this.propellerHub.rotation.z -= ((s.propRpm * 2 * Math.PI) / 60) * dt;
        }
        if (this.aileronL) this.aileronL.rotation.x = s.aileronLeftRad;
        if (this.aileronR) this.aileronR.rotation.x = s.aileronRightRad;
        if (this.flapL) this.flapL.rotation.x = s.flapRad;
        if (this.flapR) this.flapR.rotation.x = s.flapRad;
        if (this.elevator) this.elevator.rotation.x = s.elevatorRad;
        if (this.rudder) this.rudder.rotation.y = -s.rudderRad;
        if (this.stick) {
          this.stick.rotation.x = s.pitchCmd * 0.32;
          this.stick.rotation.z = -s.rollCmd * 0.32;
        }
        if (this.stickCopilot && this.stick) {
          this.stickCopilot.rotation.copy(this.stick.rotation);
        }
        if (this.throttle) {
          this.throttle.rotation.x = -(s.throttle01 - 0.5) * 1.05;
        }
        if (s.onGround) {
          if (this.wheelNose) this.wheelNose.rotation.x -= (s.groundSpeedMps / 0.185) * dt;
          if (this.wheelMainL) this.wheelMainL.rotation.x -= (s.groundSpeedMps / 0.205) * dt;
          if (this.wheelMainR) this.wheelMainR.rotation.x -= (s.groundSpeedMps / 0.205) * dt;
        }
      },
    };
    return rig;
  }

  if (spec.id === 'f16') {
    const canopy = get('F16_Canopy_Bubble_Gold');
    if (canopy && canopy.material) {
      canopy.material.side = THREE.DoubleSide;
      canopy.material.depthWrite = false;
    }
    const restQuats = new Map();
    const bind = (nm) => {
      const o = get(nm);
      if (o) restQuats.set(nm, o.quaternion.clone());
      return o;
    };
    const flaperonL = bind('Flaperon_L');
    const flaperonR = bind('Flaperon_R');
    const lefL = bind('LEF_L');
    const lefR = bind('LEF_R');
    const stabL = bind('Stabilator_L');
    const stabR = bind('Stabilator_R');
    const rudder = bind('Rudder');
    const sbUL = bind('Speedbrake_UL');
    const sbLL = bind('Speedbrake_LL');
    const sbUR = bind('Speedbrake_UR');
    const sbLR = bind('Speedbrake_LR');
    const gearNose = bind('Gear_Nose_Pivot');
    const gearNoseSteer = bind('Gear_Nose_Steer');
    const gearMainL = bind('Gear_Main_L_Pivot');
    const gearMainR = bind('Gear_Main_R_Pivot');
    const wheelNose = get('Wheel_Nose');
    const wheelMainL = get('Wheel_Main_L');
    const wheelMainR = get('Wheel_Main_R');
    const abPlume = get('Afterburner_Plume');
    const axX = new THREE.Vector3(1, 0, 0);
    const axY = new THREE.Vector3(0, 1, 0);
    const axZ = new THREE.Vector3(0, 0, 1);
    const qDelta = new THREE.Quaternion();
    const applyRot = (obj, nm, axis, rad) => {
      if (!obj) return;
      const rq = restQuats.get(nm);
      if (!rq) return;
      qDelta.setFromAxisAngle(axis, rad);
      obj.quaternion.copy(rq).multiply(qDelta);
    };
    return {
      id: 'f16',
      root: ac,
      update(s, dt) {
        const ailL = s.aileronLeftRad || 0;
        const ailR = s.aileronRightRad || 0;
        const flap = s.flapRad || 0;
        const elev = s.elevatorRad || 0;
        const rud = s.rudderRad || 0;
        const lef = s.lefRad ?? flap * 0.45;
        const sb = s.speedbrakeRad || 0;
        const steer = s.steerRad ?? -(s.yawCmd || 0) * ((32 * Math.PI) / 180);
        const ret = 1.0 - (s.gear01 ?? 1.0);
        applyRot(flaperonL, 'Flaperon_L', axX, -(ailL + flap * 0.65));
        applyRot(flaperonR, 'Flaperon_R', axX, ailR + flap * 0.65);
        applyRot(lefL, 'LEF_L', axX, lef);
        applyRot(lefR, 'LEF_R', axX, -lef);
        applyRot(stabL, 'Stabilator_L', axX, -elev);
        applyRot(stabR, 'Stabilator_R', axX, elev);
        applyRot(rudder, 'Rudder', axY, -rud);
        applyRot(sbUL, 'Speedbrake_UL', axX, -sb);
        applyRot(sbLL, 'Speedbrake_LL', axX, sb);
        applyRot(sbUR, 'Speedbrake_UR', axX, sb);
        applyRot(sbLR, 'Speedbrake_LR', axX, -sb);
        applyRot(gearNose, 'Gear_Nose_Pivot', axX, ret * 1.56);
        applyRot(gearMainL, 'Gear_Main_L_Pivot', axZ, -ret * 1.50);
        applyRot(gearMainR, 'Gear_Main_R_Pivot', axZ, ret * 1.50);
        applyRot(gearNoseSteer, 'Gear_Nose_Steer', axY, s.onGround ? -steer : 0.0);
        if (s.onGround) {
          const gs = s.groundSpeedMps || 0;
          if (wheelNose) wheelNose.rotation.x -= (gs / 0.2285) * dt;
          if (wheelMainL) wheelMainL.rotation.x -= (gs / 0.3525) * dt;
          if (wheelMainR) wheelMainR.rotation.x -= (gs / 0.3525) * dt;
        }
        if (abPlume) {
          const abAmt = Math.max(0, Math.min(1, ((s.throttle01 || 0) - 0.80) / 0.20));
          if (abAmt > 0.02) {
            abPlume.scale.set(0.85 + 0.2 * abAmt, 0.85 + 0.2 * abAmt, 0.9 + 1.45 * abAmt);
          } else {
            abPlume.scale.set(0.001, 0.001, 0.001);
          }
        }
      },
    };
  }

  // Airbus A320neo
  const ws = get('windshield_glass');
  if (ws && ws.material) {
    ws.material.side = THREE.DoubleSide;
    ws.material.depthWrite = false;
  }

  return {
    id: spec.id,
    root: ac,
    fanL: get('fan_L'),
    fanR: get('fan_R'),
    aileronL: get('aileron_L'),
    aileronR: get('aileron_R'),
    flapL: get('flap_L'),
    flapR: get('flap_R'),
    slatL: get('slat_L'),
    slatR: get('slat_R'),
    elevator: get('elevator'),
    rudder: get('rudder'),
    gearNose: get('gear_nose'),
    gearMainL: get('gear_main_L'),
    gearMainR: get('gear_main_R'),
    doorNoseL: get('gear_door_nose_L'),
    doorNoseR: get('gear_door_nose_R'),
    doorMainL: get('gear_door_main_L'),
    doorMainR: get('gear_door_main_R'),
    wheelNose: get('wheel_nose'),
    wheelMainL: get('wheel_main_L'),
    wheelMainR: get('wheel_main_R'),
    sidestickCapt: get('sidestick_capt'),
    sidestickFO: get('sidestick_fo'),
    thrustLever1: get('thrust_lever_1'),
    thrustLever2: get('thrust_lever_2'),
    update(s, dt) {
      const fanOmega = ((s.propRpm * 2 * Math.PI) / 60) * dt;
      if (this.fanL) this.fanL.rotation.z -= fanOmega;
      if (this.fanR) this.fanR.rotation.z -= fanOmega;

      if (this.aileronL) this.aileronL.rotation.x = s.aileronLeftRad;
      if (this.aileronR) this.aileronR.rotation.x = s.aileronRightRad;
      if (this.flapL) this.flapL.rotation.x = s.flapRad;
      if (this.flapR) this.flapR.rotation.x = s.flapRad;
      if (this.slatL) this.slatL.rotation.x = -s.flapRad * 0.5;
      if (this.slatR) this.slatR.rotation.x = -s.flapRad * 0.5;
      if (this.elevator) this.elevator.rotation.x = s.elevatorRad;
      if (this.rudder) this.rudder.rotation.y = -s.rudderRad;

      const ret = 1.0 - s.gear01;
      if (this.gearNose) this.gearNose.rotation.x = -ret * 1.62;
      if (this.gearMainL) this.gearMainL.rotation.z = ret * 1.48;
      if (this.gearMainR) this.gearMainR.rotation.z = -ret * 1.48;
      const doorAng = s.gear01 * 1.45;
      if (this.doorNoseL) this.doorNoseL.rotation.z = -doorAng;
      if (this.doorNoseR) this.doorNoseR.rotation.z = doorAng;
      if (this.doorMainL) this.doorMainL.rotation.z = -doorAng;
      if (this.doorMainR) this.doorMainR.rotation.z = doorAng;

      if (s.onGround) {
        if (this.wheelNose) this.wheelNose.rotation.x -= (s.groundSpeedMps / 0.38) * dt;
        if (this.wheelMainL) this.wheelMainL.rotation.x -= (s.groundSpeedMps / 0.585) * dt;
        if (this.wheelMainR) this.wheelMainR.rotation.x -= (s.groundSpeedMps / 0.585) * dt;
      }

      if (this.sidestickCapt) {
        this.sidestickCapt.rotation.x = s.pitchCmd * 0.28;
        this.sidestickCapt.rotation.z = -s.rollCmd * 0.28;
      }
      if (this.sidestickFO && this.sidestickCapt) {
        this.sidestickFO.rotation.copy(this.sidestickCapt.rotation);
      }
      if (this.thrustLever1) this.thrustLever1.rotation.x = -(s.throttle01 - 0.35) * 0.95;
      if (this.thrustLever2) this.thrustLever2.rotation.x = -(s.throttle01 - 0.35) * 0.95;
    },
  };
}
