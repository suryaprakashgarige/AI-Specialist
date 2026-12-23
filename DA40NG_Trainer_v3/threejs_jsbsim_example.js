// Drop-in Three.js + JSBSim binding for DA40NG_Trainer_v3.glb
// Coordinate system: Origin (0,0,0) = CG | Forward = -Z | Up = +Y | Right = +X
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

export async function loadDA40Trainer(url, scene) {
  const gltf = await new GLTFLoader().loadAsync(url);
  const aircraft = gltf.scene;
  // Ensure single-sheet bubble canopy renders subtly from inside VR cockpit too
  for (const gname of ['canopy_glass', 'Canopy_RearWindows_Glass']) {
    const g = aircraft.getObjectByName(gname);
    if (g && g.material) { g.material.side = THREE.DoubleSide; g.material.depthWrite = false; }
  }
  scene.add(aircraft);

  const rig = {
    root: aircraft,
    propellerHub: aircraft.getObjectByName('propeller_hub'), // spins propeller_blades child too
    aileronL: aircraft.getObjectByName('aileron_L'),
    aileronR: aircraft.getObjectByName('aileron_R'),
    flapL: aircraft.getObjectByName('flap_L'),
    flapR: aircraft.getObjectByName('flap_R'),
    elevator: aircraft.getObjectByName('elevator'),
    rudder: aircraft.getObjectByName('rudder'),
    canopy: aircraft.getObjectByName('canopy_front'),
    wheelNose: aircraft.getObjectByName('wheel_nose'),
    wheelMainL: aircraft.getObjectByName('wheel_main_L'),
    wheelMainR: aircraft.getObjectByName('wheel_main_R'),
    stick: aircraft.getObjectByName('control_stick'),
    stickCopilot: aircraft.getObjectByName('control_stick_copilot'),
    throttle: aircraft.getObjectByName('throttle_lever'),
    pfdScreen: aircraft.getObjectByName('screen_pfd_glass'),
    mfdScreen: aircraft.getObjectByName('screen_mfd_glass'),
  };

  // Optional: bind a live HTMLCanvasElement PFD to the G1000 left screen
  rig.bindLivePFD = (canvas) => {
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    rig.pfdScreen.material.map = tex;
    rig.pfdScreen.material.emissiveMap = tex;
    rig.pfdScreen.material.needsUpdate = true;
    return tex;
  };

  // Call every frame with JSBSim radians & prop RPM
  rig.updateFromJSBSim = (state, dt) => {
    if (rig.propellerHub) rig.propellerHub.rotation.z -= (state.propRpm * 2 * Math.PI / 60) * dt;
    if (rig.aileronL) rig.aileronL.rotation.x = state.aileronLeftRad;
    if (rig.aileronR) rig.aileronR.rotation.x = state.aileronRightRad;
    if (rig.flapL) rig.flapL.rotation.x = state.flapRad;
    if (rig.flapR) rig.flapR.rotation.x = state.flapRad;
    if (rig.elevator) rig.elevator.rotation.x = state.elevatorRad;
    if (rig.rudder) rig.rudder.rotation.y = state.rudderRad;
    if (rig.stick) {
      rig.stick.rotation.x = -state.pitchCmd * 0.32;
      rig.stick.rotation.z = -state.rollCmd * 0.32;
    }
    if (rig.stickCopilot && rig.stick) rig.stickCopilot.rotation.copy(rig.stick.rotation);
    if (rig.throttle) rig.throttle.rotation.x = (state.throttle01 - 0.5) * 1.05;
    if (rig.wheelNose) rig.wheelNose.rotation.x += (state.groundSpeedMps / 0.185) * dt;
    if (rig.wheelMainL) rig.wheelMainL.rotation.x += (state.groundSpeedMps / 0.205) * dt;
    if (rig.wheelMainR) rig.wheelMainR.rotation.x += (state.groundSpeedMps / 0.205) * dt;
  };

  return rig;
}
