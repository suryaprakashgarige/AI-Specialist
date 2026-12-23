import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { ATC_CAMERA_POS } from './specs.js';

export class CameraRig {
  constructor(camera, domElement) {
    this.camera = camera;
    this.mode = 'chase';
    this.controls = new OrbitControls(camera, domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.maxDistance = 600;
    this.controls.minDistance = 4;
    this.controls.enabled = false;

    this._tmpPos = new THREE.Vector3();
    this._tmpLook = new THREE.Vector3();
    this._prevTarget = new THREE.Vector3();
  }

  setMode(mode, aircraftRoot, spec) {
    this.mode = mode;
    this.controls.enabled = mode === 'orbit';
    if (mode === 'orbit' && aircraftRoot) {
      this._prevTarget.copy(aircraftRoot.position);
      this.controls.target.copy(aircraftRoot.position);
      this.camera.position.set(
        aircraftRoot.position.x + spec.chaseDist * 0.9,
        aircraftRoot.position.y + spec.chaseHeight * 1.4,
        aircraftRoot.position.z + spec.chaseDist * 0.9
      );
      this.controls.update();
    }
  }

  update(aircraftRoot, spec, dt) {
    if (!aircraftRoot || !spec) return;

    if (this.mode === 'orbit') {
      // Keep orbit centered on moving aircraft
      const dx = aircraftRoot.position.x - this._prevTarget.x;
      const dy = aircraftRoot.position.y - this._prevTarget.y;
      const dz = aircraftRoot.position.z - this._prevTarget.z;
      this.camera.position.x += dx;
      this.camera.position.y += dy;
      this.camera.position.z += dz;
      this.controls.target.copy(aircraftRoot.position);
      this._prevTarget.copy(aircraftRoot.position);
      this.controls.update();
      return;
    }

    if (this.mode === 'atc') {
      this.camera.position.set(ATC_CAMERA_POS[0], ATC_CAMERA_POS[1], ATC_CAMERA_POS[2]);
      this.camera.lookAt(aircraftRoot.position);
      return;
    }

    if (this.mode === 'cockpit') {
      const [ox, oy, oz] = spec.cockpitOffset;
      this._tmpPos.set(ox, oy, oz).applyMatrix4(aircraftRoot.matrixWorld);
      this._tmpLook.set(ox, oy - 0.04, oz - 25).applyMatrix4(aircraftRoot.matrixWorld);
      this.camera.position.copy(this._tmpPos);
      this.camera.lookAt(this._tmpLook);
      return;
    }

    // Chase camera (behind aircraft +Z local)
    const desiredPos = this._tmpPos
      .set(0, spec.chaseHeight, spec.chaseDist)
      .applyMatrix4(aircraftRoot.matrixWorld);
    const lerp = Math.min(1, dt * 6);
    this.camera.position.lerp(desiredPos, lerp);
    this._tmpLook.copy(aircraftRoot.position);
    this._tmpLook.y += 1.2;
    this.camera.lookAt(this._tmpLook);
  }
}
