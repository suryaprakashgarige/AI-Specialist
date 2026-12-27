"""Airbus A320neo Fly-By-Wire (FBW) Flight Control Computer (`ELAC/SEC/FAC` twin).

Implements the 4 canonical Airbus A320neo control laws shared identically by live
simulation (`physics_server.py`) and QTG/fault validation (`tests/qtg_validator.py`):
  - NORMAL:    1g load-factor demand pitch, roll-rate demand, auto-trim, 5 protections
               (n_z, pitch +30/-15 deg, alpha-prot/alpha-max, Vmo/Mmo, bank 67 deg)
  - FLARE:     sub-mode below 50 ft RA -> progressive nose-down bias from 30 ft RA
  - ALTERNATE: triggered by single ADIRU/hydraulic degradation (loss of attitude/bank locks)
  - DIRECT:    triggered by severe dual failure or gear-down in Alternate Law
               (proportional stick->surface, all protections off, manual trim required)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from shared.protocol import DEG, clamp


class FBWLaw(str, Enum):
    NORMAL = "NORMAL"
    FLARE = "FLARE"
    ALTERNATE = "ALTERNATE"
    DIRECT = "DIRECT"


@dataclass
class FBWOutput:
    law: FBWLaw
    elev_cmd: float          # JSBSim sign: negative = nose up
    ail_cmd: float           # JSBSim sign: positive = right wing down
    rud_cmd: float           # JSBSim sign: negative = nose right
    ths_trim_norm: float     # [-1, +1] auto-trim output
    ecam_alert: str = ""
    alpha_prot_active: bool = False
    high_speed_prot_active: bool = False
    load_limit_active: bool = False


class A320FBWComputer:
    """Deterministic 120 Hz Airbus A320neo flight control law computer."""

    VMO_KTS = 350.0
    ALPHA_PROT_DEG = 11.5
    ALPHA_MAX_DEG = 15.0
    PITCH_MAX_UP_DEG = 30.0
    PITCH_MAX_DN_DEG = -15.0
    BANK_HOLD_DEG = 33.0
    BANK_MAX_DEG = 67.0

    def __init__(self, sim_hz: int = 120) -> None:
        self.sim_hz = int(sim_hz)
        self.dt = 1.0 / max(1, self.sim_hz)
        self.law = FBWLaw.NORMAL
        self.ths_trim = 0.0
        self.flare_mem_theta_deg = 0.0
        self.flare_active = False
        self._nz_int = 0.0

    def reset(self, ths_trim_norm: float = 0.0) -> None:
        self.law = FBWLaw.NORMAL
        self.ths_trim = clamp(float(ths_trim_norm), -1.0, 1.0)
        self.flare_mem_theta_deg = 0.0
        self.flare_active = False
        self._nz_int = 0.0

    def select_law(
        self,
        fault: str,
        on_ground: bool,
        agl_ft: float,
        gear_down: bool,
        theta_deg: float,
    ) -> FBWLaw:
        if fault in ("adiru_fail_2", "dual_hyd_loss"):
            self.flare_active = False
            self.law = FBWLaw.DIRECT
            return self.law
        if fault in ("adiru_fail_1", "hyd_loss", "pitot_block"):
            self.flare_active = False
            self.law = FBWLaw.DIRECT if (gear_down and not on_ground) else FBWLaw.ALTERNATE
            return self.law
        if on_ground:
            self.flare_active = False
            self.law = FBWLaw.NORMAL
            return self.law
        # Flare sub-mode hysteresis at 50..55 ft RA (stay in FLARE across hysteresis band)
        if agl_ft <= 50.0:
            if not self.flare_active:
                self.flare_mem_theta_deg = clamp(theta_deg, -5.0, 15.0)
                self.flare_active = True
            self.law = FBWLaw.FLARE
        elif self.flare_active and agl_ft <= 55.0:
            self.law = FBWLaw.FLARE
        else:
            self.flare_active = False
            self.law = FBWLaw.NORMAL
        return self.law

    def compute(
        self,
        pitch_cmd: float,
        roll_cmd: float,
        yaw_cmd: float,
        theta_rad: float,
        phi_rad: float,
        p_rate: float,
        q_rate: float,
        r_rate: float,
        aoa_deg: float,
        beta_rad: float,
        nz_g: float,
        vc_kts: float,
        agl_ft: float,
        flap_deg: float,
        gear_down: bool,
        on_ground: bool,
        fault: str = "none",
        weight: float = 1.0,
    ) -> FBWOutput:
        w = clamp(float(weight), 0.0, 1.0)
        theta_deg = math.degrees(theta_rad)
        phi_deg = math.degrees(phi_rad)
        law = self.select_law(fault, on_ground, agl_ft, gear_down, theta_deg)

        # Direct Law (or ground roll) base mapping
        elev_base = -clamp(pitch_cmd, -1.0, 1.0)
        ail_base = clamp(roll_cmd, -1.0, 1.0)
        rud_base = -clamp(yaw_cmd, -1.0, 1.0)

        if law == FBWLaw.DIRECT or w < 1e-4:
            self._nz_int = 0.0
            return FBWOutput(
                law=law,
                elev_cmd=elev_base,
                ail_cmd=ail_base,
                rud_cmd=rud_base,
                ths_trim_norm=self.ths_trim,
                ecam_alert="USE MAN PITCH TRIM" if law == FBWLaw.DIRECT else "",
            )

        clean = flap_deg < 1.0
        nz_max = 2.5 if clean else 2.0
        nz_min = -1.0 if clean else 0.0
        alpha_prot_active = False
        high_speed_active = False
        load_limit_active = False
        alert = ""

        # --- Pitch Axis ---
        if on_ground:
            self._nz_int = 0.0
            elev_fbw = elev_base + clamp(q_rate * 0.45, -0.25, 0.25)
        elif law == FBWLaw.FLARE:
            self._nz_int = 0.0
            # Progressive nose-down bias from 30 ft RA -> touchdown (-2 deg target offset)
            bias_deg = -2.0 * clamp((30.0 - agl_ft) / 30.0, 0.0, 1.0)
            target_theta = self.flare_mem_theta_deg + bias_deg + pitch_cmd * 10.0
            err_rad = (target_theta - theta_deg) * DEG
            elev_fbw = clamp(-err_rad * 2.2 + q_rate * 1.10, -1.0, 1.0)
            alert = "FLARE"
        else:
            # 1g / cos(phi) compensated load-factor demand
            cos_phi = max(0.75, math.cos(min(abs(phi_rad), math.radians(self.BANK_HOLD_DEG))))
            nz_cmd = (1.0 / cos_phi) + pitch_cmd * (nz_max - 1.0 if pitch_cmd >= 0.0 else 1.0 - nz_min)
            nz_cmd = clamp(nz_cmd, nz_min, nz_max)
            if abs(nz_g) >= nz_max - 0.02 or nz_g <= nz_min + 0.02:
                load_limit_active = True

            # Normal Law protections
            if law == FBWLaw.NORMAL:
                # High-AoA protection (alpha-prot -> alpha-max)
                if aoa_deg >= self.ALPHA_PROT_DEG:
                    alpha_prot_active = True
                    alert = "ALPHA PROT"
                    # Blend stick demand toward holding alpha <= alpha_max
                    aoa_excess = clamp((aoa_deg - self.ALPHA_PROT_DEG) / (self.ALPHA_MAX_DEG - self.ALPHA_PROT_DEG), 0.0, 1.5)
                    nz_cmd = min(nz_cmd, 1.0 - 0.7 * max(0.0, aoa_excess - 0.5))
                # High-speed protection (above Vmo + 6 kt gently commands positive g)
                if vc_kts > self.VMO_KTS:
                    high_speed_active = True
                    alert = "OVERSPEED PROT"
                    nz_cmd = max(nz_cmd, 1.0 + clamp((vc_kts - self.VMO_KTS) / 25.0, 0.0, 0.8))

            nz_err = nz_cmd - nz_g
            if not (alpha_prot_active or high_speed_active or load_limit_active):
                self._nz_int = clamp(self._nz_int + nz_err * 0.65 * self.dt, -0.45, 0.45)
            elev_fbw = clamp(-(nz_err * 0.42 + self._nz_int) + q_rate * 0.95, -1.0, 1.0)

            # Hard pitch attitude envelope (+30 / -15 deg) in NORMAL law
            if law == FBWLaw.NORMAL:
                if theta_deg >= self.PITCH_MAX_UP_DEG - 2.0 and elev_fbw < 0.0:
                    gain = clamp((self.PITCH_MAX_UP_DEG - theta_deg) / 2.0, 0.0, 1.0)
                    elev_fbw = elev_fbw * gain + clamp((theta_deg - self.PITCH_MAX_UP_DEG) * 0.15, 0.0, 0.5)
                elif theta_deg <= self.PITCH_MAX_DN_DEG + 2.0 and elev_fbw > 0.0:
                    gain = clamp((theta_deg - self.PITCH_MAX_DN_DEG) / 2.0, 0.0, 1.0)
                    elev_fbw = elev_fbw * gain - clamp((self.PITCH_MAX_DN_DEG - theta_deg) * 0.15, 0.0, 0.5)

            # Auto-trim (THS) when stick is neutral in NORMAL / ALTERNATE law.
            # Same sign as elevator (CmTHS=-2.7, CmDe=-1.5: negative=nose-UP).
            if abs(pitch_cmd) < 0.05 and not alpha_prot_active and not high_speed_active:
                self.ths_trim = clamp(self.ths_trim + elev_fbw * (0.20 * w * self.dt), -1.0, 1.0)

        # --- Roll Axis ---
        if on_ground or law == FBWLaw.ALTERNATE:
            ail_fbw = ail_base - clamp(p_rate * 0.35, -0.45, 0.45)
            if law == FBWLaw.ALTERNATE and not alert:
                alert = "ALT LAW"
        else:
            # Roll-rate demand (max ~15 deg/s) + bank angle hold (<=33 deg) / protection (<=67 deg)
            if abs(roll_cmd) < 0.05:
                if abs(phi_deg) > self.BANK_HOLD_DEG:
                    target_phi = math.copysign(self.BANK_HOLD_DEG, phi_deg)
                    phi_err = (target_phi - phi_deg) * DEG
                    ail_fbw = clamp(phi_err * 1.4 - p_rate * 0.85, -1.0, 1.0)
                else:
                    ail_fbw = clamp(-p_rate * 0.90, -0.80, 0.80)
            else:
                p_cmd = roll_cmd * math.radians(15.0)
                ail_fbw = clamp((p_cmd - p_rate) * 2.2, -1.0, 1.0)
                # Hard bank limit protection at +/-67 deg
                if abs(phi_deg) >= self.BANK_MAX_DEG - 4.0 and (phi_deg * roll_cmd > 0.0):
                    scale = clamp((self.BANK_MAX_DEG - abs(phi_deg)) / 4.0, 0.0, 1.0)
                    ail_fbw = ail_fbw * scale - math.copysign(clamp((abs(phi_deg) - self.BANK_MAX_DEG) * 0.25, 0.0, 0.6), phi_deg)

        # --- Yaw Damper + Turn Coordination ---
        # A320neo.xml already provides active native yaw damping (r*2 - beta*5),
        # so keep FBW law free of double yaw-damper saturation.
        rud_fbw = clamp(rud_base, -1.0, 1.0)

        return FBWOutput(
            law=law,
            elev_cmd=clamp(elev_base * (1.0 - w) + elev_fbw * w, -1.0, 1.0),
            ail_cmd=clamp(ail_base * (1.0 - w) + ail_fbw * w, -1.0, 1.0),
            rud_cmd=clamp(rud_base * (1.0 - w) + rud_fbw * w, -1.0, 1.0),
            ths_trim_norm=self.ths_trim,
            ecam_alert=alert,
            alpha_prot_active=alpha_prot_active,
            high_speed_prot_active=high_speed_active,
            load_limit_active=load_limit_active,
        )
