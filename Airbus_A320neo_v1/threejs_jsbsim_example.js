// Drop-in Three.js + JSBSim + VR Glass Cockpit & Smart-Glove Sidestick Binding for Airbus_A320neo_v1.glb
// Coordinate system: Origin (0,0,0) = CG (25% MAC) | Forward = -Z | Up = +Y | Right = +X
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

export async function loadAirbusA320neo(url, scene) {
  const gltf = await new GLTFLoader().loadAsync(url);
  const ac = gltf.scene;

  // Enable subtle inside-out visibility for VR cockpit windshield without depth sorting bugs
  const ws = ac.getObjectByName('windshield_glass');
  if (ws && ws.material) {
    ws.material.side = THREE.DoubleSide;
    ws.material.depthWrite = false;
  }
  scene.add(ac);

  const get = (name) => ac.getObjectByName(name);
  const rig = {
    root: ac,
    fanL: get('fan_L'), fanR: get('fan_R'),
    reverserL: get('reverser_L'), reverserR: get('reverser_R'),
    aileronL: get('aileron_L'), aileronR: get('aileron_R'),
    flapL: get('flap_L'), flapR: get('flap_R'),
    slatL: get('slat_L'), slatR: get('slat_R'),
    spoilerL: get('spoiler_L'), spoilerR: get('spoiler_R'),
    elevator: get('elevator'), rudder: get('rudder'),
    gearNose: get('gear_nose'), gearMainL: get('gear_main_L'), gearMainR: get('gear_main_R'),
    doorNoseL: get('gear_door_nose_L'), doorNoseR: get('gear_door_nose_R'),
    doorMainL: get('gear_door_main_L'), doorMainR: get('gear_door_main_R'),
    wheelNose: get('wheel_nose'), wheelMainL: get('wheel_main_L'), wheelMainR: get('wheel_main_R'),
    sidestickCapt: get('sidestick_capt'), sidestickFO: get('sidestick_fo'),
    thrustLever1: get('thrust_lever_1'), thrustLever2: get('thrust_lever_2'),
    screens: {
      pfdCapt: get('screen_pfd_capt'), ndCapt: get('screen_nd_capt'),
      ecamUpper: get('screen_ecam_upper'), ecamLower: get('screen_ecam_lower'),
      ndFO: get('screen_nd_fo'), pfdFO: get('screen_pfd_fo'),
    },
  };

  // Bind any live HTMLCanvasElement to one of the 6 VR glass cockpit displays
  rig.bindLiveDisplay = (screenKey, canvas) => {
    const mesh = rig.screens[screenKey];
    if (!mesh) return null;
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    mesh.material.map = tex;
    mesh.material.emissiveMap = tex;
    mesh.material.needsUpdate = true;
    return tex;
  };

  // Update all 28 animated airliner components from JSBSim + smart-glove inputs
  rig.updateFromJSBSim = (s, dt) => {
    // 1. Turbofan N1 spin & translating thrust-reverser sleeves (+Z slides aft in Three.js)
    if (rig.fanL) rig.fanL.rotation.z -= (s.n1LeftRpm * 2 * Math.PI / 60) * dt;
    if (rig.fanR) rig.fanR.rotation.z -= (s.n1RightRpm * 2 * Math.PI / 60) * dt;
    if (rig.reverserL) rig.reverserL.position.z = (s.reverserLeft01 || 0) * 0.52;
    if (rig.reverserR) rig.reverserR.position.z = (s.reverserRight01 || 0) * 0.52;

    // 2. Primary & Secondary Flight Controls (all hinge-aligned!)
    if (rig.aileronL) rig.aileronL.rotation.x = s.aileronLeftRad || 0;
    if (rig.aileronR) rig.aileronR.rotation.x = s.aileronRightRad || 0;
    if (rig.flapL) rig.flapL.rotation.x = s.flapRad || 0;
    if (rig.flapR) rig.flapR.rotation.x = s.flapRad || 0;
    if (rig.slatL) rig.slatL.rotation.x = -(s.slatRad || 0);
    if (rig.slatR) rig.slatR.rotation.x = -(s.slatRad || 0);
    if (rig.spoilerL) rig.spoilerL.rotation.x = -(s.spoilerLeftRad || 0);
    if (rig.spoilerR) rig.spoilerR.rotation.x = -(s.spoilerRightRad || 0);
    if (rig.elevator) rig.elevator.rotation.x = s.elevatorRad || 0;
    if (rig.rudder) rig.rudder.rotation.y = s.rudderRad || 0;

    // 3. Retractable Gear (gear01: 1.0 = down/locked, 0.0 = retracted) & Doors
    const ret = 1.0 - (s.gear01 ?? 1.0);
    if (rig.gearNose) rig.gearNose.rotation.x = -ret * 1.62;
    if (rig.gearMainL) rig.gearMainL.rotation.z = ret * 1.48;
    if (rig.gearMainR) rig.gearMainR.rotation.z = -ret * 1.48;
    const doorAng = (s.gearDoor01 ?? (s.gear01 ?? 1.0)) * 1.45;
    if (rig.doorNoseL) rig.doorNoseL.rotation.z = -doorAng;
    if (rig.doorNoseR) rig.doorNoseR.rotation.z = doorAng;
    if (rig.doorMainL) rig.doorMainL.rotation.z = -doorAng;
    if (rig.doorMainR) rig.doorMainR.rotation.z = doorAng;

    // 4. Dual-Bogie Wheel Rolling
    if (rig.wheelNose) rig.wheelNose.rotation.x += ((s.groundSpeedMps || 0) / 0.380) * dt;
    if (rig.wheelMainL) rig.wheelMainL.rotation.x += ((s.groundSpeedMps || 0) / 0.585) * dt;
    if (rig.wheelMainR) rig.wheelMainR.rotation.x += ((s.groundSpeedMps || 0) / 0.585) * dt;

    // 5. Captain/FO Sidesticks (Smart-Glove Parity) & Dual Thrust Levers
    if (rig.sidestickCapt) {
      rig.sidestickCapt.rotation.x = -(s.pitchCmd || 0) * 0.28;
      rig.sidestickCapt.rotation.z = -(s.rollCmd || 0) * 0.28;
    }
    if (rig.sidestickFO && rig.sidestickCapt) rig.sidestickFO.rotation.copy(rig.sidestickCapt.rotation);
    if (rig.thrustLever1) rig.thrustLever1.rotation.x = ((s.throttle1 || 0) - 0.35) * 0.95;
    if (rig.thrustLever2) rig.thrustLever2.rotation.x = ((s.throttle2 || 0) - 0.35) * 0.95;
  };

  return rig;
}
