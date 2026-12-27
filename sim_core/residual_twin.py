"""Hybrid Physics-ML Residual Digital Twin (Kalman RTS Smoother + STLSQ + Trust Gate).

Implements the SINDy (Sequential Thresholded Least Squares) gray-box paradigm using
only NumPy/SciPy (zero extra heavy dependencies):
    x_dot_hybrid = x_dot_JSBSim(x, u) + g_trust(x) * f_sparse(x, u)

Components:
  1. `kalman_smooth_1d()`: Forward Kalman filter + Rauch-Tung-Striebel (RTS) backward
     smoother for constant-acceleration/velocity state & derivative estimation from
     noisy flight-test measurements.
  2. `build_poly_library()`: Degree-2 polynomial & cross-interaction basis with explicit
     human-readable term names (mirrors PySINDy `PolynomialLibrary`).
  3. `SparseResidualModel`: Fits sparse residual dynamics `Δẋ` via STLSQ + ridge
     regularization, prints discovered algebraic equations, and wraps predictions inside
     a Mahalanobis distance trust-region gate that smoothly decays to 0 outside the
     training envelope (preventing polynomial blow-up during stalls/upsets).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np


def kalman_smooth_1d(
    y: np.ndarray, dt: float, process_var: float = 0.05, meas_var: float = 0.01
) -> tuple[np.ndarray, np.ndarray]:
    """Constant-velocity Kalman filter + RTS smoother returning (x_smooth, x_dot_smooth)."""
    z = np.asarray(y, dtype=np.float64).reshape(-1)
    n = len(z)
    if n < 2:
        return z.copy(), np.zeros_like(z)

    F = np.array([[1.0, dt], [0.0, 1.0]], dtype=np.float64)
    H = np.array([[1.0, 0.0]], dtype=np.float64)
    Q = process_var * np.array([[0.25 * dt**4, 0.5 * dt**3], [0.5 * dt**3, dt**2]], dtype=np.float64)
    R = np.array([[max(1e-9, meas_var)]], dtype=np.float64)
    I2 = np.eye(2, dtype=np.float64)

    x_filt = np.zeros((n, 2), dtype=np.float64)
    P_filt = np.zeros((n, 2, 2), dtype=np.float64)
    x_pred = np.zeros((n, 2), dtype=np.float64)
    P_pred = np.zeros((n, 2, 2), dtype=np.float64)

    x = np.array([z[0], (z[1] - z[0]) / dt], dtype=np.float64)
    P = np.diag([meas_var, 1.0])

    for k in range(n):
        if k > 0:
            x = F @ x
            P = F @ P @ F.T + Q
        x_pred[k] = x
        P_pred[k] = P

        S = (H @ P @ H.T + R)[0, 0]
        K = (P @ H.T) / S
        inn = z[k] - (H @ x)[0]
        x = x + (K[:, 0] * inn)
        P = (I2 - K @ H) @ P
        x_filt[k] = x
        P_filt[k] = P

    # RTS backward smoothing pass
    x_sm = x_filt.copy()
    for k in range(n - 2, -1, -1):
        P_p = P_pred[k + 1] + 1e-12 * I2
        C = P_filt[k] @ F.T @ np.linalg.inv(P_p)
        x_sm[k] = x_filt[k] + C @ (x_sm[k + 1] - x_pred[k + 1])

    return x_sm[:, 0], x_sm[:, 1]


def build_poly_library(
    X: np.ndarray, feature_names: list[str], degree: int = 2
) -> tuple[np.ndarray, list[str]]:
    """Build polynomial candidate matrix Theta(X) with bias and degree<=2 interactions."""
    X = np.asarray(X, dtype=np.float64)
    n, d = X.shape
    cols = [np.ones((n, 1), dtype=np.float64)]
    names = ["1"]

    for i in range(d):
        cols.append(X[:, i : i + 1])
        names.append(feature_names[i])

    if degree >= 2:
        for i in range(d):
            for j in range(i, d):
                cols.append((X[:, i] * X[:, j]).reshape(n, 1))
                names.append(f"{feature_names[i]}*{feature_names[j]}" if i != j else f"{feature_names[i]}^2")

    return np.hstack(cols), names


def stlsq(
    Theta: np.ndarray,
    dX: np.ndarray,
    threshold: float = 0.02,
    alpha: float = 1e-4,
    max_iter: int = 12,
) -> np.ndarray:
    """Sequential Thresholded Least Squares (PySINDy core optimizer) with ridge term."""
    m = Theta.shape[1]
    k = dX.shape[1]
    eye_m = np.eye(m, dtype=np.float64)
    Xi = np.linalg.solve(Theta.T @ Theta + alpha * eye_m, Theta.T @ dX)

    col_norm = np.maximum(1e-8, np.linalg.norm(Theta, axis=0, keepdims=True).T)
    target_norm = np.maximum(1e-8, np.linalg.norm(dX, axis=0, keepdims=True))
    for _ in range(max_iter):
        # Threshold in normalized coefficient space so units never drown small terms
        small = np.abs(Xi * col_norm) < threshold * target_norm
        Xi[small] = 0.0
        for j in range(k):
            big = ~small[:, j]
            if not np.any(big):
                Xi[:, j] = 0.0
                continue
            Th_b = Theta[:, big]
            Xi[big, j] = np.linalg.solve(
                Th_b.T @ Th_b + alpha * np.eye(int(np.sum(big)), dtype=np.float64),
                Th_b.T @ dX[:, j],
            )
    return Xi


class SparseResidualModel:
    """Sparse interpretable residual correction model with Mahalanobis trust-region gate."""

    def __init__(
        self,
        feature_names: list[str],
        target_names: list[str],
        degree: int = 2,
        threshold: float = 0.02,
        ridge_alpha: float = 1e-3,
        trust_radius_sigma: float = 3.5,
    ) -> None:
        self.feature_names = list(feature_names)
        self.target_names = list(target_names)
        self.degree = int(degree)
        self.threshold = float(threshold)
        self.ridge_alpha = float(ridge_alpha)
        self.trust_radius_sigma = float(trust_radius_sigma)

        self.lib_names: list[str] = []
        self.xi: np.ndarray | None = None
        self.feat_mean: np.ndarray | None = None
        self.feat_std: np.ndarray | None = None
        self.inv_cov: np.ndarray | None = None

    def fit(self, X: np.ndarray, dX_res: np.ndarray) -> dict[str, Any]:
        X = np.asarray(X, dtype=np.float64)
        dX_res = np.asarray(dX_res, dtype=np.float64)
        if X.ndim != 2 or X.shape[0] < 2:
            raise ValueError(f"Expected 2D X with >= 2 samples, got shape {X.shape}")
        if X.shape[1] != len(self.feature_names):
            raise ValueError(f"Expected {len(self.feature_names)} features, got {X.shape[1]}")
        if dX_res.shape[1] != len(self.target_names):
            raise ValueError(f"Expected {len(self.target_names)} targets, got {dX_res.shape[1]}")

        self.feat_mean = np.mean(X, axis=0)
        self.feat_std = np.maximum(1e-6, np.std(X, axis=0))
        Xn = (X - self.feat_mean) / self.feat_std

        cov = np.cov(Xn.T) if Xn.shape[1] > 1 else np.array([[np.var(Xn)]])
        cov = np.atleast_2d(cov) + 1e-3 * np.eye(Xn.shape[1])
        self.inv_cov = np.linalg.inv(cov)

        Theta, self.lib_names = build_poly_library(Xn, self.feature_names, degree=self.degree)
        self.xi = stlsq(Theta, dX_res, threshold=self.threshold, alpha=self.ridge_alpha)

        pred = Theta @ self.xi
        rmse = np.sqrt(np.mean((pred - dX_res) ** 2, axis=0))
        base_rmse = np.sqrt(np.mean(dX_res**2, axis=0))
        return {
            "active_terms": int(np.sum(np.abs(self.xi) > 1e-10)),
            "total_terms": int(self.xi.size),
            "baseline_rmse": {n: round(float(v), 6) for n, v in zip(self.target_names, base_rmse)},
            "residual_rmse": {n: round(float(v), 6) for n, v in zip(self.target_names, rmse)},
        }

    def trust_weight(self, x: np.ndarray) -> float:
        """Return gate in [0, 1]: 1.0 inside training hull, decays to 0 beyond trust_radius."""
        assert self.feat_mean is not None and self.feat_std is not None and self.inv_cov is not None
        xn = (np.asarray(x, dtype=np.float64).reshape(-1) - self.feat_mean) / self.feat_std
        if not np.all(np.isfinite(xn)):
            return 0.0
        d2 = float(xn @ self.inv_cov @ xn)
        if not math.isfinite(d2) or d2 < 0.0:
            return 0.0
        d_maha = math.sqrt(d2)
        r_hi = self.trust_radius_sigma * math.sqrt(len(xn))
        r_lo = 0.65 * r_hi
        if d_maha <= r_lo:
            return 1.0
        if d_maha >= r_hi:
            return 0.0
        return float((r_hi - d_maha) / max(1e-6, r_hi - r_lo))

    def predict(self, X: np.ndarray, apply_trust_gate: bool = True) -> np.ndarray:
        assert self.xi is not None and self.feat_mean is not None and self.feat_std is not None
        X = np.atleast_2d(np.asarray(X, dtype=np.float64))
        Xn = (X - self.feat_mean) / self.feat_std
        Theta, _ = build_poly_library(Xn, self.feature_names, degree=self.degree)
        raw = Theta @ self.xi
        if not apply_trust_gate:
            return raw
        gates = np.array([self.trust_weight(X[i]) for i in range(len(X))], dtype=np.float64).reshape(-1, 1)
        return raw * gates

    def format_equations(self) -> list[str]:
        assert self.xi is not None
        eqs: list[str] = []
        for j, tname in enumerate(self.target_names):
            terms = [
                f"{self.xi[i, j]:+.4f}*{self.lib_names[i]}"
                for i in range(len(self.lib_names))
                if abs(self.xi[i, j]) > 1e-8
            ]
            eqs.append(f"Δ({tname}) = " + (" ".join(terms) if terms else "0"))
        return eqs

    def save(self, path: Path) -> Path:
        assert self.xi is not None and self.feat_mean is not None and self.feat_std is not None and self.inv_cov is not None
        payload = {
            "feature_names": self.feature_names,
            "target_names": self.target_names,
            "degree": self.degree,
            "threshold": self.threshold,
            "ridge_alpha": self.ridge_alpha,
            "trust_radius_sigma": self.trust_radius_sigma,
            "lib_names": self.lib_names,
            "xi": self.xi.tolist(),
            "feat_mean": self.feat_mean.tolist(),
            "feat_std": self.feat_std.tolist(),
            "inv_cov": self.inv_cov.tolist(),
            "equations": self.format_equations(),
        }
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path) -> SparseResidualModel:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        m = cls(
            d["feature_names"], d["target_names"],
            degree=d["degree"], threshold=d["threshold"],
            ridge_alpha=d["ridge_alpha"], trust_radius_sigma=d["trust_radius_sigma"],
        )
        m.lib_names = list(d["lib_names"])
        m.xi = np.asarray(d["xi"], dtype=np.float64)
        m.feat_mean = np.asarray(d["feat_mean"], dtype=np.float64)
        m.feat_std = np.asarray(d["feat_std"], dtype=np.float64)
        m.inv_cov = np.asarray(d["inv_cov"], dtype=np.float64)
        return m
