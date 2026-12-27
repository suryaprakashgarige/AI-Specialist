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
          this.stick.rotation.x = -s.pitchCmd * 0.32;
          this.stick.rotation.z = -s.rollCmd * 0.32;
        }
        if (this.stickCopilot && this.stick) {
          this.stickCopilot.rotation.copy(this.stick.rotation);
        }
        if (this.throttle) {
          this.throttle.rotation.x = (s.throttle01 - 0.5) * 1.05;
        }
        if (s.onGround) {
          if (this.wheelNose) this.wheelNose.rotation.x += (s.groundSpeedMps / 0.185) * dt;
          if (this.wheelMainL) this.wheelMainL.rotation.x += (s.groundSpeedMps / 0.205) * dt;
          if (this.wheelMainR) this.wheelMainR.rotation.x += (s.groundSpeedMps / 0.205) * dt;
        }
      },
    };
    return rig;
  }

  // Airbus A320neo
  const ws = get('windshield_glass');
  if (ws && ws.material) {
    ws.material.side = THREE.DoubleSide;
    ws.material.depthWrite = false;
  }

  return {
    id: 'a320',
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
        if (this.wheelNose) this.wheelNose.rotation.x += (s.groundSpeedMps / 0.38) * dt;
        if (this.wheelMainL) this.wheelMainL.rotation.x += (s.groundSpeedMps / 0.585) * dt;
        if (this.wheelMainR) this.wheelMainR.rotation.x += (s.groundSpeedMps / 0.585) * dt;
      }

      if (this.sidestickCapt) {
        this.sidestickCapt.rotation.x = -s.pitchCmd * 0.28;
        this.sidestickCapt.rotation.z = -s.rollCmd * 0.28;
      }
      if (this.sidestickFO && this.sidestickCapt) {
        this.sidestickFO.rotation.copy(this.sidestickCapt.rotation);
      }
      if (this.thrustLever1) this.thrustLever1.rotation.x = (s.throttle01 - 0.35) * 0.95;
      if (this.thrustLever2) this.thrustLever2.rotation.x = (s.throttle01 - 0.35) * 0.95;
    },
  };
}
