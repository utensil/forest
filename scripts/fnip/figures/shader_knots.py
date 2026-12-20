#!/usr/bin/env python3
"""Deterministic double-precision knot generator for FNIP WebGL shaders.

Imports the exact figure-generator ODE/EKF/agent solvers so every embedded
GLSL knot table stays 100% consistent with the static TikZ figures and prose.

Usage:
  uv run --with numpy --with scipy python3 scripts/fnip/figures/shader_knots.py --check
  uv run --with numpy --with scipy python3 scripts/fnip/figures/shader_knots.py --shader stepramp
  uv run --with numpy --with scipy python3 scripts/fnip/figures/shader_knots.py --shader burst
  uv run --with numpy --with scipy python3 scripts/fnip/figures/shader_knots.py --shader cobweb
  uv run --with numpy --with scipy python3 scripts/fnip/figures/shader_knots.py --shader ongoing
  uv run --with numpy --with scipy python3 scripts/fnip/figures/shader_knots.py --shader kalman
  uv run --with numpy --with scipy python3 scripts/fnip/figures/shader_knots.py --shader turtle
"""

import argparse
import math
import os
import sys

import numpy as np
from scipy.integrate import solve_ivp

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import ml_burst
import ml_codim2
import turtle_bowl
import wc_ongoing


def _emit_vec4_fn(name, rows, digits=4):
    """Emit a compact WebGL 1.0 / GLSL ES 1.00 safe lookup function (binary tree)."""
    n = len(rows)

    def fmt(r):
        return f"vec4({r[0]:.{digits}f},{r[1]:.{digits}f},{r[2]:.{digits}f},{r[3]:.{digits}f})"

    def build_tree(lo, hi):
        if hi - lo <= 3:
            parts = []
            for k in range(lo, hi):
                parts.append(f"if(i=={k})return {fmt(rows[k])};")
            parts.append(f"return {fmt(rows[hi])};")
            return " ".join(parts)
        mid = (lo + hi) // 2
        return f"if(i<={mid}){{{build_tree(lo, mid)}}}else{{{build_tree(mid + 1, hi)}}}"

    # Break lines at reasonable width while keeping tree balanced (depth <= 5)
    def build_lines(lo, hi, depth=0):
        if hi - lo <= 3:
            return ["  " * (depth + 1) + build_tree(lo, hi)]
        mid = (lo + hi) // 2
        ind = "  " * (depth + 1)
        out = [f"{ind}if(i<={mid}){{"]
        out.extend(build_lines(lo, mid, depth + 1))
        out.append(f"{ind}}}else{{")
        out.extend(build_lines(mid + 1, hi, depth + 1))
        out.append(f"{ind}}}")
        return out

    body = "\n".join(build_lines(0, n - 1))
    return f"// N = {n}\nvec4 {name}(int i){{\n{body}\n}}"


def _emit_vec2_fn(name, rows, digits=4):
    n = len(rows)

    def fmt(r):
        return f"vec2({r[0]:.{digits}f},{r[1]:.{digits}f})"

    def build_leaf(lo, hi):
        parts = [f"if(i=={k})return {fmt(rows[k])};" for k in range(lo, hi)]
        parts.append(f"return {fmt(rows[hi])};")
        return " ".join(parts)

    def build_lines(lo, hi, depth=0):
        if hi - lo <= 3:
            return ["  " * (depth + 1) + build_leaf(lo, hi)]
        mid = (lo + hi) // 2
        ind = "  " * (depth + 1)
        out = [f"{ind}if(i<={mid}){{"]
        out.extend(build_lines(lo, mid, depth + 1))
        out.append(f"{ind}}}else{{")
        out.extend(build_lines(mid + 1, hi, depth + 1))
        out.append(f"{ind}}}")
        return out

    body = "\n".join(build_lines(0, n - 1))
    return f"// N = {n}\nvec2 {name}(int i){{\n{body}\n}}"


def _adaptive_indices_2d(ts, xs, ys, n_target):
    """Select n_target indices proportional to normalized arc-length in (t, x, y)."""
    tn = (ts - ts[0]) / max(ts[-1] - ts[0], 1e-12)
    xn = (xs - xs.min()) / max(xs.max() - xs.min(), 1e-12)
    yn = (ys - ys.min()) / max(ys.max() - ys.min(), 1e-12)
    ds = np.sqrt(0.35 * np.diff(tn) ** 2 + np.diff(xn) ** 2 + 0.65 * np.diff(yn) ** 2)
    s = np.concatenate([[0.0], np.cumsum(ds)])
    targets = np.linspace(0.0, s[-1], n_target)
    idx = np.searchsorted(s, targets)
    idx = np.clip(idx, 0, len(ts) - 1)
    idx[0] = 0
    idx[-1] = len(ts) - 1
    return idx


def stepramp_knots():
    sol_rest = solve_ivp(
        ml_codim2.rhs_ml, (0, 500), [-36.0, 0.07],
        args=(60.0, ml_codim2.HOPF_COL), method="DOP853", rtol=1e-9, atol=1e-11,
    )
    y0 = sol_rest.y[:, -1]
    t_s = np.linspace(0.0, 220.0, 2201)
    sol_step = solve_ivp(
        ml_codim2.rhs_ml, (0.0, 220.0), y0,
        args=(lambda t: 60.0 if t < 20.0 else 85.0, ml_codim2.HOPF_COL),
        method="DOP853", rtol=1e-9, atol=1e-11, max_step=0.25, t_eval=t_s,
    )
    t_r = np.linspace(0.0, 520.0, 1041)
    sol_ramp = solve_ivp(
        ml_codim2.rhs_ml, (0.0, 520.0), y0,
        args=(lambda t: 60.0 + 25.0 * min(1.0, t / 500.0), ml_codim2.HOPF_COL),
        method="DOP853", rtol=1e-9, atol=1e-11, max_step=0.5, t_eval=t_r,
    )
    is_idx = _adaptive_indices_2d(sol_step.t, sol_step.y[0], sol_step.y[1], 64)
    ir_idx = _adaptive_indices_2d(sol_ramp.t, sol_ramp.y[0], sol_ramp.y[1], 40)
    # Also compute exact resting equilibrium along ramp I in [60, 85]
    # Pack step: (t/220, V, n, I_step)
    step_rows = [
        (sol_step.t[k] / 220.0, sol_step.y[0, k], sol_step.y[1, k], 60.0 if sol_step.t[k] < 20.0 else 85.0)
        for k in is_idx
    ]
    ramp_rows = [
        (sol_ramp.t[k] / 520.0, sol_ramp.y[0, k], sol_ramp.y[1, k], 60.0 + 25.0 * min(1.0, sol_ramp.t[k] / 500.0))
        for k in ir_idx
    ]
    return step_rows, ramp_rows


def burst_knots():
    t, V, n, ca = ml_burst.integrate_regime(1.0, t_end=450.0, t_burn=250.0, max_step=0.04, t_eval_dt=0.02)
    z = ca / (ca + 1.0)
    i0 = int(np.argmin(z[:2000]))
    i1 = i0 + 1600 + int(np.argmin(z[i0 + 1600 : i0 + 3200]))
    t_seg = t[i0 : i1 + 1] - t[i0]
    T = float(t_seg[-1])
    V_seg, n_seg, z_seg = V[i0 : i1 + 1], n[i0 : i1 + 1], z[i0 : i1 + 1]
    # Arc-length adaptive selection in 3D (V, n, z) + t -> 120 knots with exact periodic closure
    tn = t_seg / T
    Vn = (V_seg - V_seg.min()) / (V_seg.max() - V_seg.min())
    nn = (n_seg - n_seg.min()) / (n_seg.max() - n_seg.min())
    zn = (z_seg - z_seg.min()) / (z_seg.max() - z_seg.min())
    ds = np.sqrt(0.15 * np.diff(tn) ** 2 + np.diff(Vn) ** 2 + 0.7 * np.diff(nn) ** 2 + 0.5 * np.diff(zn) ** 2)
    s = np.concatenate([[0.0], np.cumsum(ds)])
    idx = np.clip(np.searchsorted(s, np.linspace(0.0, s[-1], 120)), 0, len(t_seg) - 1)
    idx[0] = 0
    idx[-1] = len(t_seg) - 1
    rows = [(t_seg[k] / T, V_seg[k], n_seg[k], z_seg[k]) for k in idx]
    # Enforce exact periodic closure on V, n, z
    rows[-1] = (1.0, rows[0][1], rows[0][2], rows[0][3])

    # Fast-subsystem limit-cycle envelope (V_min, V_max) vs z in [0.485, 0.652]
    p = ml_burst.PARAMS

    def fast_rhs(t_, y_, zval):
        Vf, nf = y_
        ICa = p["gCa"] * ml_burst.minf(Vf) * (Vf - p["ECa"])
        IKCa = p["gKCa"] * zval * (Vf - p["EK"])
        dV = (p["Iapp"] - p["gL"] * (Vf - p["EL"]) - p["gK"] * nf * (Vf - p["EK"]) - ICa - IKCa) / p["Cm"]
        dn = p["phi"] * (ml_burst.ninf(Vf) - nf) / ml_burst.tau_n(Vf)
        return [dV, dn]

    env = []
    # Sweep z from Hopf 0.481 upward until homoclinic disappearance (~0.648)
    y_seed = [8.0, 0.25]
    for zv in np.linspace(0.482, 0.646, 17):
        sol = solve_ivp(fast_rhs, (0.0, 80.0), y_seed, args=(zv,), method="DOP853", rtol=1e-8, atol=1e-10, max_step=0.05)
        tail = sol.y[0, sol.t > 50.0]
        if tail.max() - tail.min() > 2.0 and tail.min() > -25.0:
            env.append((float(zv), float(tail.min()), float(tail.max()), 0.0))
            y_seed = [float(sol.y[0, -1]), float(sol.y[1, -1])]
    return T, rows, env


def cobweb_knots():
    """Exact down-crossings at k_Ca = 1.228 + twin sensitive-dependence orbits."""
    t, V, n, ca = ml_burst.integrate_regime(1.228, t_end=800.0, t_burn=200.0, max_step=0.05)
    xs = ml_burst.down_crossings(t, V, n, ca)
    cs = [r[2] for r in xs]
    # Twin orbit starting from an actual attractor point just past V=0 down-crossing (ca ~ 1.72)
    i0 = next(i for i in range(1, len(V) - 1) if V[i - 1] >= 0.0 and V[i] < 0.0 and ca[i] > 1.720)
    y0 = [float(V[i0]), float(n[i0]), float(ca[i0])]
    dc = 8.0e-4
    sol_a = solve_ivp(ml_burst.rhs, (0.0, 120.0), y0, args=(1.228,), method="DOP853", rtol=1e-10, atol=1e-12, max_step=0.04)
    sol_b = solve_ivp(ml_burst.rhs, (0.0, 120.0), [y0[0], y0[1], y0[2] + dc], args=(1.228,), method="DOP853", rtol=1e-10, atol=1e-12, max_step=0.04)
    xa = [y0[2]] + [r[2] for r in ml_burst.down_crossings(sol_a.t, sol_a.y[0], sol_a.y[1], sol_a.y[2])]
    xb = [y0[2] + dc] + [r[2] for r in ml_burst.down_crossings(sol_b.t, sol_b.y[0], sol_b.y[1], sol_b.y[2])]
    m = min(18, len(xa), len(xb))
    twin = [(xa[k], xb[k]) for k in range(m)]
    # Smoothly sorted return-map curve sampled at 40 points
    pairs = sorted([(cs[i], cs[i + 1]) for i in range(len(cs) - 1)], key=lambda p: p[0])
    idx_s = np.linspace(0, len(pairs) - 1, 40).round().astype(int)
    scat = [pairs[k] for k in idx_s]
    return twin, scat


def ongoing_knots():
    eqs, ts, sub, sup, _ = wc_ongoing.simulate_ongoing_ensemble()
    # Exact unforced separatrix (16 points)
    sep = []
    for iv in np.linspace(0.0, 0.34, 16):
        lo, hi = 0.0, 0.48
        for _ in range(20):
            mid = 0.5 * (lo + hi)
            s = solve_ivp(wc_ongoing.wc_rhs, (0.0, 180.0), [mid, iv], args=(wc_ongoing.WC_BI,), method="RK45", rtol=1e-6, atol=1e-8)
            if s.y[0, -1] > eqs[1][0]:
                hi = mid
            else:
                lo = mid
        sep.append((0.5 * (lo + hi), float(iv)))
    # Shared adaptive time grid (dense around pulse 15..55 ms)
    t_grid = np.concatenate([
        np.linspace(0.0, 15.0, 5, endpoint=False),
        np.linspace(15.0, 60.0, 28, endpoint=False),
        np.linspace(60.0, 140.0, 16, endpoint=False),
        np.linspace(140.0, 220.0, 7),
    ])
    idx = np.clip(np.round(t_grid / 0.5).astype(int), 0, len(ts) - 1)
    # Pack vec4(t/220, E_sub, I_sub, 0) and vec4(t/220, E_sup, I_sup, 0) -> even better:
    # Pack two vec4 arrays on the SAME time grid:
    # sub: (t/220, E_sub, I_sub, E_sup), supI in separate or:
    # kSub(i) = vec4(t/220, E_sub, I_sub, 0), kSup(i) = vec4(t/220, E_sup, I_sup, 0) -> 56 knots
    sub_rows = [(ts[k] / 220.0, sub.y[0, k], sub.y[1, k], 0.0) for k in idx]
    sup_rows = [(ts[k] / 220.0, sup.y[0, k], sup.y[1, k], 0.0) for k in idx]
    return eqs, sep, sub_rows, sup_rows


def kalman_knots():
    """Exact wc_ongoing.simulate_kalman() plus covariance P_k history."""
    p = wc_ongoing.WC_OSC
    sol_tr = solve_ivp(wc_ongoing.wc_rhs, (0.0, 400.0), [0.2, 0.1], args=(p,), method="DOP853", rtol=1e-9, atol=1e-11)
    y0_true = sol_tr.y[:, -1]
    dt = 0.5
    N = 400
    ts = np.arange(N + 1) * dt
    rng = np.random.default_rng(42)
    sol_true = solve_ivp(wc_ongoing.wc_rhs, (0.0, N * dt), y0_true, args=(p,), method="DOP853", rtol=1e-9, atol=1e-11, t_eval=ts)
    Xt = sol_true.y.T
    sigma_obs = 0.03
    Yo = Xt[:, 0] + rng.normal(0.0, sigma_obs, size=N + 1)
    C_mat = np.array([[1.0, 0.0]])
    Q = np.diag([1e-5, 1e-5])
    R = np.array([[sigma_obs ** 2]])
    x_hat = np.array([0.05, 0.35])
    P = np.diag([0.05, 0.05])
    Xh = np.zeros_like(Xt)
    Ph = np.zeros((N + 1, 3))
    Xh[0] = x_hat
    Ph[0] = [P[0, 0], P[0, 1], P[1, 1]]
    for k in range(N):
        def step(y):
            k1 = np.array(wc_ongoing.wc_rhs(0.0, y, p))
            k2 = np.array(wc_ongoing.wc_rhs(0.0, y + 0.5 * dt * k1, p))
            k3 = np.array(wc_ongoing.wc_rhs(0.0, y + 0.5 * dt * k2, p))
            k4 = np.array(wc_ongoing.wc_rhs(0.0, y + dt * k3, p))
            return y + (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)
        J = wc_ongoing.wc_jac(x_hat[0], x_hat[1], p)
        F = np.eye(2) + dt * J + 0.5 * (dt ** 2) * (J @ J)
        x_pred = step(x_hat)
        P_pred = F @ P @ F.T + Q
        S = C_mat @ P_pred @ C_mat.T + R
        K = P_pred @ C_mat.T @ np.linalg.inv(S)
        x_hat = np.clip(x_pred + (K @ (Yo[k + 1] - C_mat @ x_pred)).ravel(), 0.0, 1.0)
        P = (np.eye(2) - K @ C_mat) @ P_pred
        Xh[k + 1] = x_hat
        Ph[k + 1] = [P[0, 0], P[0, 1], P[1, 1]]
    sol_open = solve_ivp(wc_ongoing.wc_rhs, (0.0, N * dt), [0.05, 0.35], args=(p,), method="DOP853", rtol=1e-9, atol=1e-11, t_eval=ts)
    Xo = sol_open.y.T

    # Verify exact parity with wc_ongoing.simulate_kalman
    ts2, Xt2, Yo2, Xh2, Xo2, _, _ = wc_ongoing.simulate_kalman()
    assert np.allclose(Xh, Xh2, atol=1e-12)

    # 121 uniform knots (~1.67 ms spacing) for silky-smooth limit-cycle arcs
    idx = np.linspace(0, N, 121).round().astype(int)
    # kState(i) = vec4(E_true, I_true, E_hat, I_hat)
    # kCov(i)   = vec4(I_open, P00*100, P01*100, P11*100)  (scaled by 100 for 4-decimal precision!)
    # kObs(i)   = vec2(E_open, y_obs)
    st_rows = [(Xt[k, 0], Xt[k, 1], Xh[k, 0], Xh[k, 1]) for k in idx]
    cv_rows = [(Xo[k, 1], Ph[k, 0] * 100.0, Ph[k, 1] * 100.0, Ph[k, 2] * 100.0) for k in idx]
    ob_rows = [(Xo[k, 0], Yo[k]) for k in idx]
    return st_rows, cv_rows, ob_rows


def turtle_knots():
    ts, Pt, Pp, Pf, Ds, modes, switches = turtle_bowl.simulate_arbitration()
    # 145 uniform knots (every 0.167 s) for smooth curved turtle arcs & exact switches
    idx = np.linspace(0, len(ts) - 1, 145).round().astype(int)
    # Re-run exact unified loop to record heading th(t) and turning rate u(t)
    pos = np.array([-0.55, -0.15])
    th = 0.1
    plat = np.array([-0.05, -0.22])
    ang_p = 0.8
    r_p, w_p = 0.68, 0.65
    D, mode = 0.58, 0
    v_t, w_max, dt = 0.62, 3.2, 0.02
    ths, us, pts_chk, ds_chk = [], [], [], []
    for k in range(int(24.0 / dt) + 1):
        fish = np.array([r_p * math.cos(ang_p), r_p * math.sin(ang_p)])
        if mode == 0 and D >= turtle_bowl.D_PLUS:
            mode = 1
        elif mode == 1 and D <= turtle_bowl.D_MINUS:
            mode = 0
        pts_chk.append(pos.copy())
        ds_chk.append(D)
        uv_p = turtle_bowl.uv_intensity(plat)
        basking = False
        if mode == 0:
            u = turtle_bowl.steer_toward(pos, th, fish, w_max, kp=4.5)
            speed = v_t
        else:
            if uv_p < turtle_bowl.UV_BASK_THRESH:
                to_uv = turtle_bowl.UV_POS - plat
                dir_uv = to_uv / (np.linalg.norm(to_uv) + 1e-9)
                push_pt = plat - dir_uv * (turtle_bowl.R_PLAT + 0.04)
                if np.linalg.norm(pos - plat) <= turtle_bowl.R_PLAT + turtle_bowl.R_TURTLE + 0.03 and np.dot(plat - pos, dir_uv) > 0:
                    target, speed = turtle_bowl.UV_POS, 0.42
                    plat = plat + dt * 0.34 * dir_uv
                    if np.linalg.norm(plat) > turtle_bowl.R_BOWL - turtle_bowl.R_PLAT:
                        plat = plat * ((turtle_bowl.R_BOWL - turtle_bowl.R_PLAT) / np.linalg.norm(plat))
                else:
                    target, speed = push_pt, v_t
                u = turtle_bowl.steer_toward(pos, th, target, w_max, kp=5.0)
            else:
                u = turtle_bowl.steer_toward(pos, th, plat, w_max, kp=5.0)
                d_on = np.linalg.norm(pos - plat)
                speed = 0.45 if d_on > 0.04 else 0.0
                if d_on < 0.14:
                    basking = True
        dD = turtle_bowl.EPS_D - (turtle_bowl.BETA_D * uv_p if basking else 0.0)
        D = max(0.0, min(1.0, D + dD * dt))
        ths.append(th)
        us.append(u)
        th = turtle_bowl.wrap(th + u * dt)
        pos = pos + dt * speed * np.array([math.cos(th), math.sin(th)])
        pos, th = turtle_bowl.project_bowl_wall(pos, th)
        ang_p += w_p * dt

    assert np.allclose(np.array(pts_chk), Pt, atol=1e-12), "turtle_knots trajectory parity mismatch"
    assert np.allclose(np.array(ds_chk), Ds, atol=1e-12), "turtle_knots deficit parity mismatch"

    # kTurtle(i) = vec4(x_t, y_t, th_t, D)
    # kEnv(i)    = vec4(x_p, y_p, mode, sign_u)
    t_rows = [(Pt[k, 0], Pt[k, 1], ths[k], Ds[k]) for k in idx]
    e_rows = [(Pf[k, 0], Pf[k, 1], float(modes[k]), float(np.clip(us[k] / w_max, -1.0, 1.0))) for k in idx]
    return switches, t_rows, e_rows


def run_check():
    s_rows, r_rows = stepramp_knots()
    assert max(r[1] for r in s_rows) > 30.0 and max(r[1] for r in r_rows) < -25.0
    T, b_rows, env = burst_knots()
    assert abs(T - 46.60) < 0.1 and len(b_rows) == 120 and len(env) >= 10
    twin, scat = cobweb_knots()
    assert abs(twin[0][1] - twin[0][0] - 8.0e-4) < 1e-7
    assert max(abs(b - a) for a, b in twin) > 0.05, "twin chaotic orbits did not diverge"
    eqs, sep, sub_r, sup_r = ongoing_knots()
    assert len(eqs) == 3 and len(sep) == 16 and len(sub_r) == 56
    st_r, cv_r, ob_r = kalman_knots()
    assert len(st_r) == 121 and cv_r[-1][3] < 0.1  # P11*100 < 0.1 => std_I < 0.032
    sw, t_r, e_r = turtle_knots()
    assert len(t_r) == 145 and len(sw) >= 2
    print(
        f"SHADER KNOTS OK: stepramp=({len(s_rows)},{len(r_rows)}), "
        f"burst=(T={T:.2f},N={len(b_rows)},env={len(env)}), "
        f"cobweb=(twin={len(twin)},div={abs(twin[-1][1]-twin[-1][0]):.4f},scat={len(scat)}), "
        f"ongoing=(sep={len(sep)},N={len(sub_r)}), "
        f"kalman=(N={len(st_r)},stdI_end={math.sqrt(cv_r[-1][3]/100.0):.4f}), "
        f"turtle=(N={len(t_r)},switches={[(round(a,2),b) for a,b in sw]})",
        file=sys.stderr,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--shader", choices=["stepramp", "burst", "cobweb", "ongoing", "kalman", "turtle"])
    args = ap.parse_args()
    if args.check:
        run_check()
    if args.shader == "stepramp":
        s_rows, r_rows = stepramp_knots()
        print(_emit_vec4_fn("getStep", s_rows))
        print(_emit_vec4_fn("getRamp", r_rows))
    elif args.shader == "burst":
        T, b_rows, env = burst_knots()
        print(f"// T = {T:.4f}")
        print(_emit_vec4_fn("getBurst", b_rows))
        print(_emit_vec4_fn("getEnv", env))
    elif args.shader == "cobweb":
        twin, scat = cobweb_knots()
        print(_emit_vec2_fn("getTwin", twin, digits=4))
        print(_emit_vec2_fn("getScat", scat, digits=4))
    elif args.shader == "ongoing":
        eqs, sep, sub_r, sup_r = ongoing_knots()
        print(_emit_vec2_fn("getSep", sep))
        print(_emit_vec4_fn("getSub", sub_r))
        print(_emit_vec4_fn("getSup", sup_r))
    elif args.shader == "kalman":
        st_r, cv_r, ob_r = kalman_knots()
        print(_emit_vec4_fn("getState", st_r))
        print(_emit_vec4_fn("getCov", cv_r))
        print(_emit_vec2_fn("getObs", ob_r))
    elif args.shader == "turtle":
        sw, t_r, e_r = turtle_knots()
        print(f"// switches = {sw}")
        print(_emit_vec4_fn("getTurtle", t_r))
        print(_emit_vec4_fn("getEnv", e_r))


if __name__ == "__main__":
    main()
