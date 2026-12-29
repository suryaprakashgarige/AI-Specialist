import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { AIRPORTS, AIRCRAFT_SPECS, LIGHTING_PRESETS, getSpawnsForAirport } from './specs.js';
import { loadAircraftRig } from './aircraftRig.js';
import { FlightModel } from './flightModel.js';
import { CameraRig } from './cameras.js';
import { JSBSimClient } from './jsbsimClient.js';
import { WorldCollider } from './worldCollider.js';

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
const camera = new THREE.PerspectiveCamera(58, window.innerWidth / window.innerHeight, 0.5, 20000);
const cameraRig = new CameraRig(camera, renderer.domElement);
const flightModel = new FlightModel();
const worldCollider = new WorldCollider();
flightModel.collider = worldCollider;
const jsbsim = new JSBSimClient();
const physicsStatusEl = document.getElementById('physics-status');

jsbsim.onStatusChange = (connected) => {
  if (connected) {
    physicsStatusEl.textContent = 'JSBSim 6-DOF';
    physicsStatusEl.className = 'phys-pill jsbsim';
    jsbsim.sendAircraft(activeSpec.id, buildSpawnPayload(activeSpawnKey, activeSpec), activeAirportKey);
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
const skyGeo = new THREE.SphereGeometry(16000, 32, 16);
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
let activeAirportKey = 'modern_airport_v2';
function applyLighting(key) {
  currentLightingKey = key;
  const p = LIGHTING_PRESETS[key];
  const airport = AIRPORTS[activeAirportKey] || AIRPORTS.modern_airport_v2;
  const fogNear = airport.fogNear ?? p.fogNear;
  const fogFar = airport.fogFar ?? p.fogFar;
  skyMat.uniforms.topColor.value.setHex(p.skyTop);
  skyMat.uniforms.horizonColor.value.setHex(p.skyHorizon);
  scene.fog = new THREE.Fog(p.fogColor, fogNear, fogFar);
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
const dracoLoader = new DRACOLoader();
dracoLoader.setDecoderPath('/draco/');
const airportLoader = new GLTFLoader();
airportLoader.setDRACOLoader(dracoLoader);
const airportCache = new Map();
let activeAirportScene = null;
const aircraftCache = new Map();
let activeRig = null;
let activeSpec = AIRCRAFT_SPECS.da40;
let activeSpawnKey = 'runway09';
let syncCtrlFromJsbsim = false;
let aircraftLoadToken = 0;
let airportLoadToken = 0;

function setLoader(msg, pct) {
  loadingStatus.textContent = msg;
  loadingFill.style.width = `${Math.round(pct * 100)}%`;
}

function buildSpawnPayload(spawnKey, spec, airportKey = activeAirportKey) {
  const spawns = getSpawnsForAirport(airportKey);
  const sp = { ...(spawns[spawnKey] || spawns.runway09) };
  if (sp.airborne && spec.approachMps) {
    sp.speedMps = spec.approachMps;
  }
  return sp;
}

async function ensureAirportLoaded(airportKey) {
  const airport = AIRPORTS[airportKey] || AIRPORTS.modern_airport_v2;
  if (activeAirportScene) {
    activeAirportScene.visible = false;
  }
  if (!airportCache.has(airport.id)) {
    loadingOverlay.classList.remove('hidden');
    setLoader(`Loading ${airport.name}…`, 0.1);
    const gltf = await new Promise((resolve, reject) => {
      airportLoader.load(
        airport.url,
        resolve,
        (evt) => {
          if (evt.total) {
            setLoader(
              `Loading ${airport.name}… ${Math.round((evt.loaded / evt.total) * 100)}%`,
              0.1 + (evt.loaded / evt.total) * 0.55
            );
          }
        },
        reject
      );
    });
    gltf.scene.traverse((obj) => {
      if (obj.isMesh) {
        obj.receiveShadow = true;
      }
    });
    scene.add(gltf.scene);
    airportCache.set(airport.id, gltf.scene);
  }
  activeAirportKey = airport.id;
  activeAirportScene = airportCache.get(airport.id);
  activeAirportScene.visible = true;
  worldCollider.loadAirport(airport.id);
  const airportSelectEl = document.getElementById('airport-select');
  if (airportSelectEl) airportSelectEl.value = airport.id;
  applyLighting(currentLightingKey);
}

async function selectAirport(airportKey) {
  const token = ++airportLoadToken;
  await ensureAirportLoaded(airportKey);
  if (token !== airportLoadToken) return;
  loadingOverlay.classList.add('hidden');
  if (activeRig) {
    const sp = buildSpawnPayload(activeSpawnKey, activeSpec);
    syncCtrlFromJsbsim = Boolean(sp.airborne);
    flightModel.reset(activeSpec, sp);
    jsbsim.sendReset(sp, activeAirportKey);
    syncAircraftTransform();
    cameraRig.setMode(cameraRig.mode, activeRig.root, activeSpec);
  }
}

async function selectAircraft(key, { switchToDefaultAirport = true } = {}) {
  const token = ++aircraftLoadToken;
  activeSpec = AIRCRAFT_SPECS[key] || AIRCRAFT_SPECS.da40;
  const targetAirport = switchToDefaultAirport
    ? activeSpec.defaultAirport || 'modern_airport_v2'
    : activeAirportKey;
  if (targetAirport !== activeAirportKey || !activeAirportScene) {
    await ensureAirportLoaded(targetAirport);
    if (token !== aircraftLoadToken) return;
  }
  if (activeRig) {
    activeRig.root.visible = false;
  }
  if (!aircraftCache.has(activeSpec.id)) {
    loadingOverlay.classList.remove('hidden');
    setLoader(`Loading ${activeSpec.name}…`, 0.65);
    const rig = await loadAircraftRig(activeSpec, (p) => {
      if (token === aircraftLoadToken) {
        setLoader(`Loading ${activeSpec.name}… ${Math.round(p * 100)}%`, 0.65 + p * 0.35);
      }
    });
    if (token !== aircraftLoadToken) {
      scene.add(rig.root);
      rig.root.visible = false;
      aircraftCache.set(activeSpec.id, rig);
      return;
    }
    scene.add(rig.root);
    aircraftCache.set(activeSpec.id, rig);
  }
  if (token !== aircraftLoadToken) return;
  loadingOverlay.classList.add('hidden');
  activeRig = aircraftCache.get(activeSpec.id);
  activeRig.root.visible = true;
  const sp = buildSpawnPayload(activeSpawnKey, activeSpec);
  syncCtrlFromJsbsim = Boolean(sp.airborne);
  flightModel.reset(activeSpec, sp);
  jsbsim.sendAircraft(activeSpec.id, sp, activeAirportKey);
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
  const kt = Math.round((s.measuredSpeedMps ?? s.speedMps) * 1.94384);
  const groundY = s.groundY ?? 0.105;
  const restAgl = activeSpec.restAglM ?? activeSpec.gearHeightM;
  const altFt = Math.max(0, Math.round((s.y - (groundY + restAgl)) * 3.28084));
  const hdgDeg = (((-s.headingRad * 180) / Math.PI) % 360 + 360) % 360;
  tIas.textContent = `${kt} kt`;
  tAlt.textContent = `${altFt} ft`;
  tHdg.textContent = `${String(Math.round(hdgDeg)).padStart(3, '0')}°`;
  tThr.textContent = `${Math.round(s.throttle01 * 100)}%`;
  tPitch.textContent = `${(((s.measuredPitchRad ?? s.pitchRad) * 180) / Math.PI).toFixed(1)}°`;
  tRoll.textContent = `${(s.measuredRollDeg != null ? -s.measuredRollDeg : (s.rollRad * 180) / Math.PI).toFixed(1)}°`;
  tFlaps.textContent = `${Math.round(s.flapDeg)}°`;
  tGear.textContent = activeSpec.hasRetractableGear
    ? s.gear01 > 0.9 ? 'DN' : s.gear01 < 0.1 ? 'UP' : 'TR'
    : 'FIX';
  if (s.activeFault === 'crash_press_R' && s.lastLanding && s.lastLanding.hitObstacle) {
    physicsStatusEl.textContent = `IMPACT: ${s.lastLanding.hitObstacle} (${s.lastLanding.hitPart || 'BODY'}) @ ${Math.round(s.lastLanding.impactSpeedKts || 0)} kt — Press R`;
    physicsStatusEl.className = 'phys-pill local';
  } else if (jsbsim.connected) {
    physicsStatusEl.textContent = 'JSBSim 6-DOF';
    physicsStatusEl.className = 'phys-pill jsbsim';
  } else {
    physicsStatusEl.textContent = 'Local Physics';
    physicsStatusEl.className = 'phys-pill local';
  }
}

// Wire UI
document.getElementById('aircraft-select').addEventListener('change', (e) => {
  selectAircraft(e.target.value);
});
document.getElementById('airport-select').addEventListener('change', (e) => {
  selectAirport(e.target.value);
});
document.getElementById('spawn-select').addEventListener('change', (e) => {
  activeSpawnKey = e.target.value;
  const sp = buildSpawnPayload(activeSpawnKey, activeSpec);
  syncCtrlFromJsbsim = Boolean(sp.airborne);
  flightModel.reset(activeSpec, sp);
  jsbsim.sendReset(sp, activeAirportKey);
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
  syncCtrlFromJsbsim = Boolean(sp.airborne);
  flightModel.reset(activeSpec, sp);
  jsbsim.sendReset(sp, activeAirportKey);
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
  if (e.repeat) return;
  if (e.code === 'KeyF') flightModel.cycleFlaps();
  if (e.code === 'KeyG') flightModel.toggleGear();
  if (e.code === 'KeyE' || e.code === 'KeyQ') syncCtrlFromJsbsim = false;
  if (e.code === 'KeyR') {
    const sp = buildSpawnPayload(activeSpawnKey, activeSpec);
    syncCtrlFromJsbsim = Boolean(sp.airborne);
    flightModel.reset(activeSpec, sp);
    jsbsim.sendReset(sp, activeAirportKey);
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
  const dt = Math.min(clock.getDelta(), 0.05);
  const localState = flightModel.step(dt);

  let s = localState;
  if (jsbsim.connected) {
    if (jsbsim.latestState && !rigOverride.enabled) {
      s = {
        ...jsbsim.latestState,
        pitchCmd: localState.pitchCmd,
        rollCmd: localState.rollCmd,
      };
      if (syncCtrlFromJsbsim && typeof s.throttle01 === 'number') {
        flightModel.state.throttle01 = Math.max(0, Math.min(1, s.throttle01));
        syncCtrlFromJsbsim = false;
      }
      flightModel.state.x = s.x;
      flightModel.state.y = s.y;
      flightModel.state.z = s.z;
      flightModel.state.headingRad = s.headingRad;
      flightModel.state.pitchRad = s.pitchRad;
      flightModel.state.rollRad = s.rollRad;
      flightModel.state.speedMps = s.speedMps ?? flightModel.state.speedMps;
      flightModel.state.onGround = Boolean(s.onGround);
      if (typeof s.flapDeg === 'number') {
        flightModel.state.flapDeg = s.flapDeg;
        flightModel.state.flapRad = (s.flapDeg * Math.PI) / 180;
        const fi = [0, 15, 30, 40].indexOf(Math.round(s.flapDeg));
        if (fi >= 0) flightModel.flapStep = fi;
      }
      if (typeof s.gear01 === 'number') {
        flightModel.state.gear01 = s.gear01;
        flightModel.gearTarget = s.gear01 > 0.5 ? 1 : 0;
      }
      const hSpd = s.speedMps ?? 0;
      flightModel.vx = -Math.sin(s.headingRad) * hSpd;
      flightModel.vz = -Math.cos(s.headingRad) * hSpd;
      flightModel.vy = (s.verticalSpeedFpm ?? 0) / 196.85;
    }
    if (!syncCtrlFromJsbsim && !rigOverride.enabled) {
      ctrlTick += dt;
      if (ctrlTick >= 0.02) {
        ctrlTick = 0;
        jsbsim.sendControls({
          throttle01: flightModel.state.throttle01,
          pitchCmd: localState.pitchCmd,
          rollCmd: localState.rollCmd,
          yawCmd: localState.yawCmd,
          pitchTrim: (flightModel.keys.has('BracketRight') ? 1 : 0) - (flightModel.keys.has('BracketLeft') ? 1 : 0),
          brake: flightModel.keys.has('Space'),
          leftBrake: flightModel.keys.has('Space') || flightModel.keys.has('KeyZ') ? 1.0 : 0.0,
          rightBrake: flightModel.keys.has('Space') || flightModel.keys.has('KeyX') ? 1.0 : 0.0,
          flapDeg: flightModel.state.flapDeg,
          gearTarget: flightModel.gearTarget,
        });
      }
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
