// Exact coordinates derived from Modern_Airport_v2/specs.json
// Blender Z-up (x, y, z) -> glTF / Three.js Y-up (x, z, -y)

export const AIRPORTS = {
  modern_airport_v2: {
    id: 'modern_airport_v2',
    name: 'Modern Airport v2 (960 m)',
    url: '/assets/Modern_Airport_v2.glb',
    runwayLengthM: 960,
    runwayTopY: 0.105,
    fogNear: 900,
    fogFar: 3800,
    spawns: {
      runway09: {
        label: 'Runway 09',
        x: -410,
        groundY: 0.105,
        z: 210,
        headingDeg: 90,
        speedMps: 0,
        airborne: false,
      },
      runway27: {
        label: 'Runway 27',
        x: 410,
        groundY: 0.105,
        z: 210,
        headingDeg: 270,
        speedMps: 0,
        airborne: false,
      },
      gate3: {
        label: 'Gate 3 (Apron)',
        x: 0,
        groundY: 0.052,
        z: 34.5,
        headingDeg: 0,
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
    },
  },
  intl_hub_v1: {
    id: 'intl_hub_v1',
    name: 'Intl Hub v1 (3000 m)',
    url: '/assets/Intl_Hub_v1.glb',
    runwayLengthM: 3000,
    runwayTopY: 0.105,
    fogNear: 1200,
    fogFar: 11500,
    spawns: {
      runway09: {
        label: 'Runway 09',
        x: -1430,
        groundY: 0.105,
        z: 240,
        headingDeg: 90,
        speedMps: 0,
        airborne: false,
      },
      runway27: {
        label: 'Runway 27',
        x: 1430,
        groundY: 0.105,
        z: 240,
        headingDeg: 270,
        speedMps: 0,
        airborne: false,
      },
      gate3: {
        label: 'Gate 3 (Apron)',
        x: 0,
        groundY: 0.052,
        z: 34.5,
        headingDeg: 0,
        speedMps: 0,
        airborne: false,
      },
      approach: {
        label: 'Final Approach (09)',
        x: -2460,
        groundY: 0.105,
        altOffset: 65,
        z: 240,
        headingDeg: 90,
        speedMps: 72.02,
        airborne: true,
      },
    },
  },
};

export function getSpawnsForAirport(airportKey) {
  return (AIRPORTS[airportKey] || AIRPORTS.modern_airport_v2).spawns;
}

export const AIRPORT_URL = AIRPORTS.modern_airport_v2.url;

export const AIRCRAFT_SPECS = {
  da40: {
    id: 'da40',
    name: 'Diamond DA40 NG',
    url: '/assets/DA40NG_Trainer_v4.glb',
    defaultAirport: 'modern_airport_v2',
    gearHeightM: 1.02,
    restAglM: 0.9044,
    cockpitOffset: [ -0.28, 0.62, -0.15 ], // local (x, y, z) in aircraft frame (-Z forward)
    chaseDist: 14,
    chaseHeight: 4.5,
    approachMps: 36.01,
    approachFlapDeg: 15,
    cruiseSpeedMps: 68, // ~132 kt
    stallSpeedMps: 30.4, // ~59.1 KIAS @ 1310 kg MTOM (matches shared/protocol.py)
    maxSpeedMps: 88.5,   // 172 KIAS (matches shared/protocol.py)
    accelMps2: 5.5,
    climbRateGain: 0.35,
    hasRetractableGear: false,
    maxRpm: 2300,
    idleRpm: 650,
  },
  a320: {
    id: 'a320',
    name: 'Airbus A320-200 (Legacy)',
    url: '/assets/Airbus_A320neo_v2.glb',
    defaultAirport: 'intl_hub_v1',
    gearHeightM: 4.05,
    restAglM: 2.573,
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
  a320neo: {
    id: 'a320neo',
    name: 'Airbus A320neo (LEAP-1A26 + FBW)',
    url: '/assets/Airbus_A320neo_v2.glb',
    defaultAirport: 'intl_hub_v1',
    gearHeightM: 4.05,
    restAglM: 2.573,
    cockpitOffset: [ -0.52, 0.98, -16.1 ],
    chaseDist: 52,
    chaseHeight: 14,
    approachMps: 72.02,
    approachFlapDeg: 30,
    cruiseSpeedMps: 132,
    stallSpeedMps: 56,
    maxSpeedMps: 180,
    accelMps2: 6.5,
    climbRateGain: 0.45,
    hasRetractableGear: true,
    maxRpm: 3200,
    idleRpm: 500,
  },
  f16: {
    id: 'f16',
    name: 'F-16C Block 50 (JSBSim F110)',
    url: '/assets/F16C_Block50_v4.glb',
    defaultAirport: 'intl_hub_v1',
    gearHeightM: 0.0,
    restAglM: 1.6606,
    cockpitOffset: [ 0.0, 2.32, -3.28 ],
    chaseDist: 20,
    chaseHeight: 5.2,
    approachMps: 79.74,
    approachFlapDeg: 0,
    cruiseSpeedMps: 215,
    stallSpeedMps: 62,
    maxSpeedMps: 340,
    accelMps2: 14.5,
    climbRateGain: 0.72,
    hasRetractableGear: true,
    maxRpm: 3200,
    idleRpm: 1920,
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
