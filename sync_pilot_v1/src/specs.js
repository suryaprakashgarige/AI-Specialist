// Exact coordinates derived from Modern_Airport_v2/specs.json
// Blender Z-up (x, y, z) -> glTF / Three.js Y-up (x, z, -y)

export const AIRPORT_URL = '/assets/Modern_Airport_v2.glb';

export const AIRCRAFT_SPECS = {
  da40: {
    id: 'da40',
    name: 'Diamond DA40 NG',
    url: '/assets/DA40NG_Trainer_v4.glb',
    gearHeightM: 1.02,
    cockpitOffset: [ -0.28, 0.62, -0.15 ], // local (x, y, z) in aircraft frame (-Z forward)
    chaseDist: 14,
    chaseHeight: 4.5,
    approachMps: 36.01,
    approachFlapDeg: 15,
    cruiseSpeedMps: 68, // ~132 kt
    stallSpeedMps: 27,  // ~52 kt
    maxSpeedMps: 85,    // ~165 kt
    accelMps2: 5.5,
    climbRateGain: 0.35,
    hasRetractableGear: false,
    maxRpm: 2300,
    idleRpm: 650,
  },
  a320: {
    id: 'a320',
    name: 'Airbus A320neo',
    url: '/assets/Airbus_A320neo_v2.glb',
    gearHeightM: 4.05,
    cockpitOffset: [ -0.52, 0.98, -16.1 ],
    chaseDist: 52,
    chaseHeight: 14,
    approachMps: 72.02,
    approachFlapDeg: 30,
    cruiseSpeedMps: 128, // ~250 kt (compact sim scale)
    stallSpeedMps: 56,   // ~109 kt
    maxSpeedMps: 160,    // ~311 kt
    accelMps2: 6.2,
    climbRateGain: 0.42,
    hasRetractableGear: true,
    maxRpm: 3200,
    idleRpm: 500,
  },
};

// In Three.js Y-up:
// Runway 09->27 lies along X axis at Blender Y = -210 -> Three.js Z = +210
// runway_top = 0.105 m, apron_top = 0.052 m
export const SPAWNS = {
  runway09: {
    label: 'Runway 09',
    x: -410,
    groundY: 0.105,
    z: 210,
    headingDeg: 90, // East (+X)
    speedMps: 0,
    airborne: false,
  },
  runway27: {
    label: 'Runway 27',
    x: 410,
    groundY: 0.105,
    z: 210,
    headingDeg: 270, // West (-X)
    speedMps: 0,
    airborne: false,
  },
  gate3: {
    label: 'Gate 3 (Apron)',
    x: 0,
    groundY: 0.052,
    z: 28, // Blender Y ~ -28 -> Three.js Z = +28
    headingDeg: 0, // Facing North / terminal (-Z)
    speedMps: 0,
    airborne: false,
  },
  approach: {
    label: 'Final Approach (09)',
    x: -1570,
    groundY: 0.105,
    altOffset: 65,
    z: 210,
    headingDeg: 90,
    speedMps: 36.01,
    airborne: true,
  },
};

// ATC Tower cab in Three.js Y-up (Blender [255, 35, 42] -> [255, 42, -35])
export const ATC_CAMERA_POS = [255, 43, -35];

// Lighting presets matching Modern_Airport_v2/specs.json
export const LIGHTING_PRESETS = {
  daylight: {
    label: 'Daylight',
    skyTop: 0x3b7dd8,
    skyHorizon: 0xdbeafe,
    fogColor: 0xcbdcf0,
    fogNear: 900,
    fogFar: 3800,
    sunColor: 0xfff5e4,
    sunIntensity: 2.8,
    sunPos: [320, 260, 220],
    hemiSky: 0xdbeafe,
    hemiGround: 0x5c6652,
    hemiIntensity: 1.0,
    exposure: 1.0,
  },
  golden: {
    label: 'Golden Hour',
    skyTop: 0x1e3a6d,
    skyHorizon: 0xf6a96e,
    fogColor: 0xd9a07c,
    fogNear: 750,
    fogFar: 3400,
    sunColor: 0xffb26b,
    sunIntensity: 2.6,
    sunPos: [380, 75, 190],
    hemiSky: 0xfbd3a8,
    hemiGround: 0x3f3834,
    hemiIntensity: 0.72,
    exposure: 1.12,
  },
};
