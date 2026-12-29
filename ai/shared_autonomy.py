"""Cognitive Shared Autonomy Arbiter for SYNC-PILOT (ACSD44).

Blends pilot and AI control frames via:
    a_cmd = (1 - alpha) * a_human + alpha * a_ai

Supports 4 modes with hysteresis so pilot and AI never tug-of-war:
  - MANUAL:       alpha = 0.00
  - ASSIST:       alpha in [0.15, 0.45] (gentle guidance/damping)
  - SHARED:       adaptive alpha in [0.00, 0.85] rising with W(t) + envelope risk
  - AUTO_RECOVER: alpha = 1.00 during extreme upset until stabilized >= 0.8 s
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from ai.cognitive_estimator import WorkloadEstimate
from shared.protocol import AutonomyMode, ControlFrame, clamp


@dataclass
class ArbiterDecision:
    mode: AutonomyMode
    alpha: float
    workload: float
    risk: float
    effort: float
    override_active: bool
    auto_recover_active: bool
    reason: str


class SharedAutonomyArbiter:
    """Smoothly arbitrates authority alpha between human pilot and RL policy."""

    def __init__(
        self,
        override_stick_threshold: float = 0.35,
        override_instant_threshold: float = 0.65,
        override_hold_sec: float = 0.20,
        override_cooldown_sec: float = 1.5,
        recover_clear_sec: float = 0.8,
        fixed_alpha: float | None = None,
    ) -> None:
        self.override_stick_threshold = float(override_stick_threshold)
        self.override_instant_threshold = float(override_instant_threshold)
        self.override_hold_sec = float(override_hold_sec)
        self.override_cooldown_sec = float(override_cooldown_sec)
        self.recover_clear_sec = float(recover_clear_sec)
        self.fixed_alpha = None if fixed_alpha is None else clamp(float(fixed_alpha), 0.0, 1.0)

        self.alpha = 0.0
        self._stick_held_s = 0.0
        self._override_cooldown_s = 0.0
        self._recover_active = False
        self._recover_stable_s = 0.0

    def reset(self) -> None:
        self.alpha = 0.0
        self._stick_held_s = 0.0
        self._override_cooldown_s = 0.0
        self._recover_active = False
        self._recover_stable_s = 0.0

    def _check_override(self, human_cf: ControlFrame, dt: float) -> tuple[bool, bool]:
        """Return (override_active_including_cooldown, active_human_input_now)."""
        mag = max(abs(human_cf.pitch), abs(human_cf.roll))
        active_now = False
        if human_cf.override_flag or (human_cf.clutch and mag >= self.override_instant_threshold):
            self._stick_held_s = self.override_hold_sec
            self._override_cooldown_s = self.override_cooldown_sec
            return True, True
        if human_cf.clutch and mag >= self.override_stick_threshold:
            self._stick_held_s += dt
            if self._stick_held_s >= self.override_hold_sec:
                self._override_cooldown_s = self.override_cooldown_sec
                active_now = True
                return True, True
        else:
            self._stick_held_s = max(0.0, self._stick_held_s - dt * 2.0)

        if self._override_cooldown_s > 0.0:
            self._override_cooldown_s = max(0.0, self._override_cooldown_s - dt)
            return True, active_now
        return False, False

    def blend(
        self,
        requested_mode: AutonomyMode,
        human_cf: ControlFrame,
        ai_cf: ControlFrame | None,
        est: WorkloadEstimate,
        dt: float = 0.05,
        allow_auto_recover: bool = True,
    ) -> tuple[ControlFrame, ArbiterDecision]:
        dt = max(1e-3, float(dt))
        h = human_cf.clamped()

        if requested_mode == AutonomyMode.MANUAL or ai_cf is None:
            self.alpha = 0.0
            self._recover_active = False
            self._recover_stable_s = 0.0
            return h, ArbiterDecision(
                mode=AutonomyMode.MANUAL,
                alpha=0.0,
                workload=est.workload,
                risk=est.risk,
                effort=est.effort,
                override_active=False,
                auto_recover_active=False,
                reason="manual",
            )

        a = ai_cf.clamped()
        override_active, override_now = self._check_override(h, dt)

        # Hysteresis latch for extreme-upset AUTO_RECOVER (clear cleanly when disallowed or explicitly overridden)
        if not allow_auto_recover:
            self._recover_active = False
            self._recover_stable_s = 0.0
        elif h.override_flag:
            self._recover_active = False
            self._recover_stable_s = 0.0
        elif est.extreme_upset:
            self._recover_active = True
            self._recover_stable_s = 0.0
        elif self._recover_active:
            if est.risk < 0.35 and not est.extreme_upset:
                self._recover_stable_s += dt
                if self._recover_stable_s >= self.recover_clear_sec:
                    self._recover_active = False
                    self._recover_stable_s = 0.0
            else:
                self._recover_stable_s = 0.0

        # Compute target authority alpha
        if self._recover_active:
            target_alpha = 1.0
            eff_mode = AutonomyMode.AUTO_RECOVER
            reason = est.reason or "upset_recovery"
            rise_rate, drop_rate = 6.0, 2.0
            # Never emit contradictory override_active=True while authority is locked to 1.0
            override_active = False
            override_now = False
        elif requested_mode == AutonomyMode.AUTO_RECOVER:
            target_alpha = 1.0
            eff_mode = AutonomyMode.AUTO_RECOVER
            reason = "full_autopilot"
            rise_rate, drop_rate = 4.0, 4.0
        elif self.fixed_alpha is not None and not override_active:
            target_alpha = self.fixed_alpha
            eff_mode = requested_mode
            reason = "fixed_alpha"
            rise_rate, drop_rate = 2.0, 4.0
        elif override_active:
            target_alpha = 0.0
            eff_mode = requested_mode
            reason = "pilot_override"
            rise_rate, drop_rate = 1.5, 4.5
        elif requested_mode == AutonomyMode.ASSIST:
            # Gentle floor 0.15 rising smoothly to 0.45 with workload/risk
            target_alpha = clamp(0.15 + 0.30 * max(est.workload, est.risk), 0.15, 0.45)
            eff_mode = AutonomyMode.ASSIST
            reason = est.reason
            rise_rate, drop_rate = 1.2, 1.8
        else:  # SHARED (Adaptive Cognitive Shared Autonomy)
            # Deadband below W=0.18 leaves calm flying to the human; scales up to 0.85
            drive = max(est.workload, est.risk * 0.95)
            if drive <= 0.18:
                target_alpha = 0.0
            else:
                norm = clamp((drive - 0.18) / (0.85 - 0.18), 0.0, 1.0)
                target_alpha = 0.85 * math.pow(norm, 1.15)
            eff_mode = AutonomyMode.SHARED
            reason = est.reason
            rise_rate, drop_rate = 1.8, 2.2

        # Rate-limit alpha for smooth, predictable authority transfers
        max_delta = (rise_rate if target_alpha > self.alpha else drop_rate) * dt
        self.alpha = clamp(self.alpha + clamp(target_alpha - self.alpha, -max_delta, max_delta), 0.0, 1.0)

        w_ai = self.alpha
        w_hu = 1.0 - w_ai
        blended = ControlFrame(
            source=f"blend:{eff_mode.value}:{w_ai:.2f}",
            epoch=h.epoch,
            pitch=w_hu * h.pitch + w_ai * a.pitch,
            roll=w_hu * h.roll + w_ai * a.roll,
            yaw=w_hu * h.yaw + w_ai * a.yaw,
            throttle=w_hu * h.throttle + w_ai * a.throttle,
            flap_cmd=a.flap_cmd if (eff_mode == AutonomyMode.AUTO_RECOVER or w_ai >= 0.95) else h.flap_cmd,
            gear_cmd=a.gear_cmd if (eff_mode == AutonomyMode.AUTO_RECOVER or w_ai >= 0.95) else h.gear_cmd,
            brake=h.brake if w_ai < 0.95 else False,
            left_brake=h.left_brake if w_ai < 0.95 else 0.0,
            right_brake=h.right_brake if w_ai < 0.95 else 0.0,
            clutch=h.clutch,
            override_flag=override_now,
            sas_enabled=h.sas_enabled if w_ai < 0.99 else False,
        ).clamped()

        return blended, ArbiterDecision(
            mode=eff_mode,
            alpha=round(self.alpha, 4),
            workload=est.workload,
            risk=est.risk,
            effort=est.effort,
            override_active=override_now,
            auto_recover_active=self._recover_active,
            reason=reason,
        )
