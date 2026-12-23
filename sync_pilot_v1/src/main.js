import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { AIRPORT_URL, AIRCRAFT_SPECS, SPAWNS, LIGHTING_PRESETS } from './specs.js';
import { loadAircraftRig } from './aircraftRig.js';
import { FlightModel } from './flightModel.js';
import { CameraRig } from './cameras.js';
import { JSBSimClient } from './jsbsimClient.js';

const container = document.getElementById('canvas-root');
const loadingOverlay = document.getElementById('loading-overlay');
const loadingStatus = document.getElementById('loading-status');
const loadingFill = document.getElementById('loading-fill');

// Renderer with AgX tone mapping (matching Blender studio parity)
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
container.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(58, window.innerWidth / window.innerHeight, 0.25, 8000);
const cameraRig = new CameraRig(camera, renderer.domElement);
const flightModel = new FlightModel();
const jsbsim = new JSBSimClient();
const physicsStatusEl = document.getElementById('physics-status');

jsbsim.onStatusChange = (connected) => {
  if (connected) {
    physicsStatusEl.textContent = 'JSBSim 6-DOF';
    physicsStatusEl.className = 'phys-pill jsbsim';
    jsbsim.sendAircraft(activeSpec.id, buildSpawnPayload(activeSpawnKey, activeSpec));
  } else {
    physicsStatusEl.textContent = 'Local Physics';
    physicsStatusEl.className = 'phys-pill local';
  }
};
jsbsim.connect();

// Lighting
const hemiLight = new THREE.HemisphereLight(0xdbeafe, 0x5c6652, 1.0);
scene.add(hemiLight);

const sunLight = new THREE.DirectionalLight(0xfff5e4, 2.8);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.near = 20;
sunLight.shadow.camera.far = 1600;
const d = 320;
sunLight.shadow.camera.left = -d;
sunLight.shadow.camera.right = d;
sunLight.shadow.camera.top = d;
sunLight.shadow.camera.bottom = -d;
sunLight.shadow.bias = -0.0005;
scene.add(sunLight);

// Gradient sky dome
const skyGeo = new THREE.SphereGeometry(5200, 32, 16);
const skyMat = new THREE.ShaderMaterial({
  side: THREE.BackSide,
  depthWrite: false,
  uniforms: {
    topColor: { value: new THREE.Color(LIGHTING_PRESETS.daylight.skyTop) },
    horizonColor: { value: new THREE.Color(LIGHTING_PRESETS.daylight.skyHorizon) },
  },
  vertexShader: `
    varying vec3 vWorldPos;
    void main() {
      vec4 wp = modelMatrix * vec4(position, 1.0);
      vWorldPos = wp.xyz;
      gl_Position = projectionMatrix * viewMatrix * wp;
    }
  `,
  fragmentShader: `
    uniform vec3 topColor;
    uniform vec3 horizonColor;
    varying vec3 vWorldPos;
    void main() {
      float h = normalize(vWorldPos).y;
      float t = pow(max(h, 0.0), 0.55);
      gl_FragColor = vec4(mix(horizonColor, topColor, t), 1.0);
    }
  `,
});
const skyDome = new THREE.Mesh(skyGeo, skyMat);
scene.add(skyDome);

let currentLightingKey = 'daylight';
function applyLighting(key) {
  currentLightingKey = key;
  const p = LIGHTING_PRESETS[key];
  skyMat.uniforms.topColor.value.setHex(p.skyTop);
  skyMat.uniforms.horizonColor.value.setHex(p.skyHorizon);
  scene.fog = new THREE.Fog(p.fogColor, p.fogNear, p.fogFar);
  sunLight.color.setHex(p.sunColor);
  sunLight.intensity = p.sunIntensity;
  sunLight.position.set(...p.sunPos);
  hemiLight.color.setHex(p.hemiSky);
  hemiLight.groundColor.setHex(p.hemiGround);
  hemiLight.intensity = p.hemiIntensity;
  renderer.toneMappingExposure = p.exposure;
  document.getElementById('lighting-btn').textContent = p.label;
}
applyLighting('daylight');

// State
const aircraftCache = new Map();
let activeRig = null;
let activeSpec = AIRCRAFT_SPECS.da40;
let activeSpawnKey = 'runway09';

function setLoader(msg, pct) {
  loadingStatus.textContent = msg;
  loadingFill.style.width = `${Math.round(pct * 100)}%`;
}

function buildSpawnPayload(spawnKey, spec) {
  const sp = { ...SPAWNS[spawnKey] };
  if (sp.airborne && spec.approachMps) {
    sp.speedMps = spec.approachMps;
  }
  return sp;
}

async function selectAircraft(key) {
  activeSpec = AIRCRAFT_SPECS[key];
  if (activeRig) {
    activeRig.root.visible = false;
  }
  if (!aircraftCache.has(key)) {
    loadingOverlay.classList.remove('hidden');
    setLoader(`Loading ${activeSpec.name}…`, 0.3);
    const rig = await loadAircraftRig(activeSpec, (p) => {
      setLoader(`Loading ${activeSpec.name}… ${Math.round(p * 100)}%`, 0.3 + p * 0.65);
    });
    scene.add(rig.root);
    aircraftCache.set(key, rig);
    loadingOverlay.classList.add('hidden');
  }
  activeRig = aircraftCache.get(key);
  activeRig.root.visible = true;
  const sp = buildSpawnPayload(activeSpawnKey, activeSpec);
  flightModel.reset(activeSpec, sp);
  jsbsim.sendAircraft(key, sp);
  syncAircraftTransform();
  cameraRig.setMode(cameraRig.mode, activeRig.root, activeSpec);
}

function syncAircraftTransform() {
  if (!activeRig) return;
  const s = flightModel.state;
  activeRig.root.position.set(s.x, s.y, s.z);
  activeRig.root.rotation.order = 'YXZ';
  activeRig.root.rotation.set(s.pitchRad, s.headingRad, s.rollRad);
  activeRig.root.updateMatrixWorld(true);
}

// Telemetry DOM refs
const tIas = document.getElementById('t-ias');
const tAlt = document.getElementById('t-alt');
const tHdg = document.getElementById('t-hdg');
const tThr = document.getElementById('t-thr');
const tPitch = document.getElementById('t-pitch');
const tRoll = document.getElementById('t-roll');
const tFlaps = document.getElementById('t-flaps');
const tGear = document.getElementById('t-gear');

function updateHUD(s) {
  const kt = Math.round(s.speedMps * 1.94384);
  const altFt = Math.max(0, Math.round((s.y - (0.105 + activeSpec.gearHeightM)) * 3.28084));
  const hdgDeg = (((-s.headingRad * 180) / Math.PI) % 360 + 360) % 360;
  tIas.textContent = `${kt} kt`;
  tAlt.textContent = `${altFt} ft`;
  tHdg.textContent = `${String(Math.round(hdgDeg)).padStart(3, '0')}°`;
  tThr.textContent = `${Math.round(s.throttle01 * 100)}%`;
  tPitch.textContent = `${((s.pitchRad * 180) / Math.PI).toFixed(1)}°`;
  tRoll.textContent = `${((s.rollRad * 180) / Math.PI).toFixed(1)}°`;
  tFlaps.textContent = `${Math.round(s.flapDeg)}°`;
  tGear.textContent = activeSpec.hasRetractableGear
    ? s.gear01 > 0.9 ? 'DN' : s.gear01 < 0.1 ? 'UP' : 'TR'
    : 'FIX';
}

// Wire UI
document.getElementById('aircraft-select').addEventListener('change', (e) => {
  selectAircraft(e.target.value);
});
document.getElementById('spawn-select').addEventListener('change', (e) => {
  activeSpawnKey = e.target.value;
  const sp = buildSpawnPayload(activeSpawnKey, activeSpec);
  flightModel.reset(activeSpec, sp);
  jsbsim.sendReset(sp);
  syncAircraftTransform();
});
document.getElementById('camera-select').addEventListener('change', (e) => {
  cameraRig.setMode(e.target.value, activeRig?.root, activeSpec);
});
document.getElementById('lighting-btn').addEventListener('click', () => {
  applyLighting(currentLightingKey === 'daylight' ? 'golden' : 'daylight');
});
document.getElementById('reset-btn').addEventListener('click', () => {
  const sp = buildSpawnPayload(activeSpawnKey, activeSpec);
  flightModel.reset(activeSpec, sp);
  jsbsim.sendReset(sp);
  syncAircraftTransform();
});
document.getElementById('test-toggle-btn').addEventListener('click', () => {
  document.getElementById('rig-panel').classList.toggle('hidden');
});

// Control surface override panel
const rigOverride = {
  enabled: false,
  aileronDeg: 0,
  elevatorDeg: 0,
  rudderDeg: 0,
  flapDeg: 0,
  gearPct: 100,
  rpmPct: 20,
};
flightModel.override = rigOverride;
document.getElementById('rig-override-chk').addEventListener('change', (e) => {
  rigOverride.enabled = e.target.checked;
});
const sliderBindings = [
  ['s-ail', 'v-ail', 'aileronDeg', '°'],
  ['s-elv', 'v-elv', 'elevatorDeg', '°'],
  ['s-rud', 'v-rud', 'rudderDeg', '°'],
  ['s-flp', 'v-flp', 'flapDeg', '°'],
  ['s-ger', 'v-ger', 'gearPct', '%'],
  ['s-rpm', 'v-rpm', 'rpmPct', '%'],
];
for (const [sid, vid, prop, unit] of sliderBindings) {
  const el = document.getElementById(sid);
  const valEl = document.getElementById(vid);
  el.addEventListener('input', () => {
    rigOverride[prop] = Number(el.value);
    valEl.textContent = `${el.value}${unit}`;
  });
}

// Keyboard controls
window.addEventListener('keydown', (e) => {
  flightModel.keys.add(e.code);
  if (e.code === 'KeyF') flightModel.cycleFlaps();
  if (e.code === 'KeyG') flightModel.toggleGear();
  if (e.code === 'KeyR') {
    const sp = buildSpawnPayload(activeSpawnKey, activeSpec);
    flightModel.reset(activeSpec, sp);
    jsbsim.sendReset(sp);
    syncAircraftTransform();
  }
  if (e.code === 'KeyC') {
    const sel = document.getElementById('camera-select');
    const modes = ['chase', 'cockpit', 'orbit', 'atc'];
    const next = modes[(modes.indexOf(cameraRig.mode) + 1) % modes.length];
    sel.value = next;
    cameraRig.setMode(next, activeRig?.root, activeSpec);
  }
});
window.addEventListener('keyup', (e) => {
  flightModel.keys.delete(e.code);
});

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// Boot
async function init() {
  try {
    setLoader('Loading Modern_Airport_v2…', 0.1);
    const dracoLoader = new DRACOLoader();
    dracoLoader.setDecoderPath('/draco/');
    const gltfLoader = new GLTFLoader();
    gltfLoader.setDRACOLoader(dracoLoader);
    const airportGltf = await new Promise((resolve, reject) => {
      gltfLoader.load(
        AIRPORT_URL,
        resolve,
        (evt) => {
          if (evt.total) setLoader(`Loading Modern_Airport_v2… ${Math.round((evt.loaded / evt.total) * 100)}%`, 0.1 + (evt.loaded / evt.total) * 0.5);
        },
        reject
      );
    });
    airportGltf.scene.traverse((obj) => {
      if (obj.isMesh) {
        obj.receiveShadow = true;
      }
    });
    scene.add(airportGltf.scene);

    setLoader(`Loading ${AIRCRAFT_SPECS.da40.name}…`, 0.65);
    await selectAircraft('da40');
    loadingOverlay.classList.add('hidden');
  } catch (err) {
    console.error(err);
    setLoader(`Failed to load assets: ${err.message}`, 1);
  }
}

const clock = new THREE.Clock();
let ctrlTick = 0;
function animate() {
  requestAnimationFrame(animate);
  const dt = clock.getDelta();
  const localState = flightModel.step(dt);

  let s = localState;
  if (jsbsim.connected) {
    ctrlTick += dt;
    if (ctrlTick >= 0.02) {
      ctrlTick = 0;
      jsbsim.sendControls({
        throttle01: localState.throttle01,
        pitchCmd: localState.pitchCmd,
        rollCmd: localState.rollCmd,
        yawCmd: localState.yawCmd,
        brake: flightModel.keys.has('Space'),
        flapDeg: flightModel.state.flapDeg,
        gearTarget: flightModel.gearTarget,
      });
    }
    if (jsbsim.latestState && !rigOverride.enabled) {
      s = {
        ...jsbsim.latestState,
        pitchCmd: localState.pitchCmd,
        rollCmd: localState.rollCmd,
      };
      flightModel.state.x = s.x;
      flightModel.state.y = s.y;
      flightModel.state.z = s.z;
      flightModel.state.headingRad = s.headingRad;
      flightModel.state.pitchRad = s.pitchRad;
      flightModel.state.rollRad = s.rollRad;
    }
  }

  syncAircraftTransform();
  if (activeRig) activeRig.update(s, dt);
  cameraRig.update(activeRig?.root, activeSpec, dt);
  updateHUD(s);
  renderer.render(scene, camera);
}

init();
animate();
