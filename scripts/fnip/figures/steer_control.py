#!/usr/bin/env python3
"""Reproducible numerics, TikZ figures, and shader knots for FNIP Chapter 9
(linear controllability, exact ZOH EKF+LQR Wilson-Cowan stabilization, and
exact minimum-energy nonlinear phase steering).

Usage:
  uv run --with numpy --with scipy python3 scripts/fnip/figures/steer_control.py --check
  uv run --with numpy --with scipy python3 scripts/fnip/figures/steer_control.py --fig wclqr
  uv run --with numpy --with scipy python3 scripts/fnip/figures/steer_control.py --fig phase
  uv run --with numpy --with scipy python3 scripts/fnip/figures/steer_control.py --shader wclqr
"""

import argparse
import math
import sys

import numpy as np
from scipy.integrate import solve_ivp
from scipy.linalg import eigvals, expm, solve_discrete_are
from scipy.optimize import brentq, root


# ---------------------------------------------------------------------------
# Part 1: Exact fnip-0204 Wilson-Cowan oscillatory model + exact ZOH EKF + LQR
# ---------------------------------------------------------------------------

W_EE, W_EI, W_IE, W_II = 16.0, 12.0, 15.0, 3.0
A_E, TH_E, A_I, TH_I = 1.3, 4.0, 2.0, 3.7
TAU_MS = 10.0
H_E, H_I = 1.25, 0.0
DT_MS = 0.5
T_END_MS = 400.0
T_ON_MS = 160.0
SIGMA_OBS = 0.03
U_MAX = 2.0


def _sig(x, a, th):
    return 1.0 / (1.0 + np.exp(-a * (x - th))) - 1.0 / (1.0 + np.exp(a * th))


def wc_rhs(E, I, u=0.0):
    xe = W_EE * E - W_EI * I + H_E + u
    xi = W_IE * E - W_II * I + H_I
    return np.array(
        [
            (-E + (1.0 - E) * _sig(xe, A_E, TH_E)) / TAU_MS,
            (-I + (1.0 - I) * _sig(xi, A_I, TH_I)) / TAU_MS,
        ],
        dtype=float,
    )


def wc_linearization_and_lqr():
    sol = root(lambda z: wc_rhs(z[0], z[1], 0.0), [0.20, 0.12])
    assert sol.success
    x_star = sol.x
    eps = 1e-7
    A_c = np.column_stack(
        [
            (wc_rhs(x_star[0] + eps, x_star[1]) - wc_rhs(x_star[0] - eps, x_star[1])) / (2.0 * eps),
            (wc_rhs(x_star[0], x_star[1] + eps) - wc_rhs(x_star[0], x_star[1] - eps)) / (2.0 * eps),
        ]
    )
    B_c = ((wc_rhs(x_star[0], x_star[1], eps) - wc_rhs(x_star[0], x_star[1], -eps)) / (2.0 * eps)).reshape(2, 1)
    M_zoh = expm(np.block([[A_c * DT_MS, B_c * DT_MS], [np.zeros((1, 3))]]))
    A_d = M_zoh[:2, :2]
    B_d = M_zoh[:2, 2:3]
    Q_c = np.diag([10.0, 10.0])
    R_c = np.array([[0.2]])
    P_c = solve_discrete_are(A_d, B_d, Q_c, R_c)
    K = np.linalg.solve(R_c + B_d.T @ P_c @ B_d, B_d.T @ P_c @ A_d)
    return x_star, A_c, B_c, A_d, B_d, Q_c, R_c, P_c, K


def simulate_wc_closed_loop(seed=42):
    x_star, _, _, _, _, _, _, _, K = wc_linearization_and_lqr()
    C_m = np.array([[1.0, 0.0]])
    Q_e = np.diag([1e-5, 1e-5])
    R_e = np.array([[SIGMA_OBS ** 2]])
    rng = np.random.default_rng(seed)

    n_steps = int(round(T_END_MS / DT_MS))
    ts = np.arange(n_steps) * DT_MS
    x_true = np.array([0.12, 0.06], dtype=float)
    x_hat = np.array([0.05, 0.35], dtype=float)
    Pi = np.diag([0.05, 0.05])
    eps = 1e-7

    Xt = np.zeros((n_steps, 2))
    Xh = np.zeros((n_steps, 2))
    U = np.zeros(n_steps)

    for k in range(n_steps):
        t_k = ts[k]
        y_k = x_true[0] + rng.normal(0.0, SIGMA_OBS)
        s_inn = float((C_m @ Pi @ C_m.T + R_e)[0, 0])
        L_k = (Pi @ C_m.T) / s_inn
        x_hat = np.clip(x_hat + L_k[:, 0] * (y_k - x_hat[0]), 0.0, 1.0)
        Pi = (np.eye(2) - L_k @ C_m) @ Pi

        u_k = (
            float(np.clip((-K @ (x_hat - x_star)).item(), -U_MAX, U_MAX))
            if t_k >= T_ON_MS
            else 0.0
        )
        Xt[k] = x_true
        Xh[k] = x_hat
        U[k] = u_k

        k1 = wc_rhs(x_true[0], x_true[1], u_k)
        k2 = wc_rhs(*(x_true + 0.5 * DT_MS * k1), u_k)
        k3 = wc_rhs(*(x_true + 0.5 * DT_MS * k2), u_k)
        k4 = wc_rhs(*(x_true + DT_MS * k3), u_k)
        x_true = x_true + (DT_MS / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)

        h1 = wc_rhs(x_hat[0], x_hat[1], u_k)
        h2 = wc_rhs(*(x_hat + 0.5 * DT_MS * h1), u_k)
        h3 = wc_rhs(*(x_hat + 0.5 * DT_MS * h2), u_k)
        h4 = wc_rhs(*(x_hat + DT_MS * h3), u_k)
        x_hat_next = np.clip(x_hat + (DT_MS / 6.0) * (h1 + 2.0 * h2 + 2.0 * h3 + h4), 0.0, 1.0)

        J_loc = np.column_stack(
            [
                (wc_rhs(x_hat[0] + eps, x_hat[1], u_k) - wc_rhs(x_hat[0] - eps, x_hat[1], u_k)) / (2.0 * eps),
                (wc_rhs(x_hat[0], x_hat[1] + eps, u_k) - wc_rhs(x_hat[0], x_hat[1] - eps, u_k)) / (2.0 * eps),
            ]
        )
        F_k = np.eye(2) + DT_MS * J_loc + 0.5 * (DT_MS ** 2) * (J_loc @ J_loc)
        Pi = F_k @ Pi @ F_k.T + Q_e
        x_hat = x_hat_next

    return ts, Xt, Xh, U, x_star


# ---------------------------------------------------------------------------
# Part 2: Exact Nonlinear Minimum-L2-Energy Phase Steering (Liberzon Maximization)
# ---------------------------------------------------------------------------

OMEGA = 1.0
T0 = 2.0 * np.pi / OMEGA


def solve_phase_steering(factor, n_grid=8001):
    """Solve exact Beltrami/HJ phase steering for Z(theta) = 1 - cos(theta)."""
    T_tgt = factor * T0
    th = np.linspace(0.0, 2.0 * np.pi, n_grid)
    Z = 1.0 - np.cos(th)
    E_min = -(OMEGA ** 2) / (2.0 * np.max(Z) ** 2)
    E_lo = E_min + 1e-9 if factor > 1.0 else 0.0
    E_hi = 0.0 if factor > 1.0 else 10.0
    E_star = brentq(lambda e: np.trapezoid(1.0 / np.sqrt(OMEGA ** 2 + 2.0 * e * Z ** 2), th) - T_tgt, E_lo, E_hi)

    v = np.sqrt(OMEGA ** 2 + 2.0 * E_star * Z ** 2)
    q = 2.0 * E_star / (v + OMEGA)
    u = q * Z
    J_opt = float(0.5 * np.trapezoid((u ** 2) / v, th))
    Phi_2pi = float(np.trapezoid(q, th))
    J_hj = Phi_2pi - E_star * T_tgt

    # Reconstruct time grid t(theta) = int_0^theta dxi / v(xi)
    dt_dth = 1.0 / v
    t_of_th = np.concatenate([[0.0], np.cumsum(0.5 * (dt_dth[:-1] + dt_dth[1:]) * np.diff(th))])

    # Forward canonical Pontryagin ODE (Liberzon maximization: p_dot = -p^2 Z Z')
    sol = solve_ivp(
        lambda t, y: [OMEGA + y[1] * (1.0 - np.cos(y[0])) ** 2, -(y[1] ** 2) * (1.0 - np.cos(y[0])) * np.sin(y[0])],
        [0.0, T_tgt],
        [0.0, E_star / OMEGA],
        rtol=1e-11,
        atol=1e-13,
    )
    fwd_err = float(abs(sol.y[0, -1] - 2.0 * np.pi))

    # Benchmarks (weak-input proportional u_1 = c Z(theta) and constant pulse u_0)
    u0 = None
    J0 = None
    c1 = None
    J1 = None
    if factor < 1.0:
        u0 = brentq(lambda c: np.trapezoid(1.0 / (OMEGA + c * Z), th) - T_tgt, 0.0, 5.0)
        J0 = float(0.5 * (u0 ** 2) * T_tgt)
        c1 = brentq(lambda c: np.trapezoid(1.0 / (OMEGA + c * Z ** 2), th) - T_tgt, 0.0, 5.0)
        J1 = float(0.5 * np.trapezoid((c1 * Z) ** 2 / (OMEGA + c1 * Z ** 2), th))
        v1 = OMEGA + c1 * Z ** 2
        t1_of_th = np.concatenate([[0.0], np.cumsum(0.5 * (1.0 / v1[:-1] + 1.0 / v1[1:]) * np.diff(th))])
    else:
        t1_of_th = None

    return {
        "T": T_tgt,
        "E": E_star,
        "J": J_opt,
        "J_hj": J_hj,
        "fwd_err": fwd_err,
        "th": th,
        "t": t_of_th,
        "u": u,
        "u0": u0,
        "J0": J0,
        "c1": c1,
        "J1": J1,
        "t1": t1_of_th,
        "max_Zu": float(np.max(np.abs(Z * u)) / OMEGA),
    }


def run_check():
    # 1. Exact ZOH DARE + non-resonance + EKF+LQR suppression
    x_star, A_c, B_c, A_d, B_d, Q_c, R_c, P_c, K = wc_linearization_and_lqr()
    dare_res = np.linalg.norm(
        P_c - (Q_c + A_d.T @ P_c @ A_d - A_d.T @ P_c @ B_d @ np.linalg.solve(R_c + B_d.T @ P_c @ B_d, B_d.T @ P_c @ A_d))
    )
    assert dare_res < 1e-12
    ev_c = eigvals(A_c)
    non_res = float(DT_MS * abs(ev_c[0] - ev_c[1]))
    assert non_res < 2.0 * np.pi
    cl_eigs = np.abs(eigvals(A_d - B_d @ K))
    assert np.all(cl_eigs < 1.0)

    ts, Xt, Xh, U, _ = simulate_wc_closed_loop()
    pre = (ts >= 80.0) & (ts < T_ON_MS)
    post = (ts >= 260.0) & (ts < T_END_MS)
    rms_pre = float(np.sqrt(np.mean(np.sum((Xt[pre] - x_star) ** 2, axis=1))))
    rms_post = float(np.sqrt(np.mean(np.sum((Xt[post] - x_star) ** 2, axis=1))))
    u_rms = float(np.sqrt(np.mean(U[post] ** 2)))
    assert rms_post < 0.15 * rms_pre

    # 2. Exact nonlinear phase steering (advance 0.75 T0 & strong delay 2.5 T0)
    adv = solve_phase_steering(0.75)
    dly = solve_phase_steering(2.5)
    assert abs(adv["J"] - adv["J_hj"]) < 1e-8 and adv["fwd_err"] < 1e-7
    assert abs(dly["J"] - dly["J_hj"]) < 1e-8 and dly["fwd_err"] < 1e-7
    assert adv["J"] < adv["J1"] < adv["J0"]

    print(
        f"WC exact ZOH: (E*,I*)=({x_star[0]:.5f},{x_star[1]:.5f}), K=({K[0,0]:.4f},{K[0,1]:.4f}), "
        f"|eig|={cl_eigs[0]:.4f}, non-res={non_res:.4f}, RMS {rms_pre:.4f}->{rms_post:.4f} "
        f"({(1 - rms_post/rms_pre)*100:.1f}% drop, u_rms={u_rms:.4f})"
    )
    print(
        f"Phase adv 0.75 T0: E*={adv['E']:+.6f}, J*={adv['J']:.6f}, J1={adv['J1']:.6f}, J0={adv['J0']:.6f}, "
        f"HJ err={abs(adv['J']-adv['J_hj']):.2e}, fwd err={adv['fwd_err']:.2e}, max|Zu|/w={adv['max_Zu']:.4f}"
    )
    print(
        f"Phase dly 2.50 T0: E*={dly['E']:+.6f}, J*={dly['J']:.6f}, HJ err={abs(dly['J']-dly['J_hj']):.2e}, "
        f"fwd err={dly['fwd_err']:.2e}"
    )
    print("steer_control.py --check OK")


def emit_wclqr_tikz():
    ts, Xt, Xh, U, x_star = simulate_wc_closed_loop()

    def tx(t):
        return (t / T_END_MS) * 4.5

    def y_ei(v):
        return (v / 0.36) * 2.55

    def y_u(u):
        return 1.275 + (u / 0.65) * 1.05

    idx = np.linspace(0, len(ts) - 1, 160, dtype=int)
    pts_E = " ".join(f"({tx(ts[i]):.3f},{y_ei(Xt[i,0]):.3f})" for i in idx)
    pts_I = " ".join(f"({tx(ts[i]):.3f},{y_ei(Xt[i,1]):.3f})" for i in idx)
    pts_Ih = " ".join(f"({tx(ts[i]):.3f},{y_ei(min(0.36, Xh[i,1])):.3f})" for i in idx)
    pts_U = " ".join(f"({tx(ts[i]):.3f},{y_u(U[i]):.3f})" for i in idx)

    lines = [
        r"\begin{tikzpicture}[line cap=round,line join=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.85,-0.55) rectangle (10.55,3.40);",
        # Left panel: E(t) and I(t)
        r"\begin{scope}",
        rf"  \fill[black!8] ({tx(T_ON_MS):.3f},0) rectangle (4.50,2.55);",
        r"  \draw[->] (0,0) -- (4.70,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,2.80) node[above] {$E,I$};",
        rf"  \draw ({tx(160):.3f},0) -- ({tx(160):.3f},-0.05) node[below] {{$160$}};",
        rf"  \draw ({tx(400):.3f},0) -- ({tx(400):.3f},-0.05) node[below] {{$400$}};",
        rf"  \draw (0,{y_ei(0.15):.3f}) -- (-0.05,{y_ei(0.15):.3f}) node[left] {{$0.15$}};",
        rf"  \draw (0,{y_ei(0.30):.3f}) -- (-0.05,{y_ei(0.30):.3f}) node[left] {{$0.30$}};",
        rf"  \draw[black!45,densely dotted] (0,{y_ei(x_star[0]):.3f}) -- (4.50,{y_ei(x_star[0]):.3f});",
        rf"  \draw[black!45,densely dotted] (0,{y_ei(x_star[1]):.3f}) -- (4.50,{y_ei(x_star[1]):.3f});",
        rf"  \draw[thick,black] plot coordinates {{{pts_E}}};",
        rf"  \draw[thick,black!55] plot coordinates {{{pts_I}}};",
        rf"  \draw[densely dashed,black!80] plot coordinates {{{pts_Ih}}};",
        r"  \node[above] at (2.40,2.75) {States $E(t)$, $I(t)$ and $\hat I(t)$};",
        r"\end{scope}",
        # Right panel: control u(t)
        r"\begin{scope}[xshift=5.55cm]",
        rf"  \fill[black!8] ({tx(T_ON_MS):.3f},0) rectangle (4.50,2.55);",
        r"  \draw[->] (0,0) -- (4.70,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,2.80) node[above] {$u$};",
        rf"  \draw[black!45,densely dotted] (0,1.275) -- (4.50,1.275);",
        rf"  \draw ({tx(160):.3f},0) -- ({tx(160):.3f},-0.05) node[below] {{$160$}};",
        rf"  \draw ({tx(400):.3f},0) -- ({tx(400):.3f},-0.05) node[below] {{$400$}};",
        rf"  \draw (0,{y_u(0.5):.3f}) -- (-0.05,{y_u(0.5):.3f}) node[left] {{$0.5$}};",
        rf"  \draw (0,1.275) -- (-0.05,1.275) node[left] {{$0$}};",
        rf"  \draw (0,{y_u(-0.5):.3f}) -- (-0.05,{y_u(-0.5):.3f}) node[left] {{$-0.5$}};",
        rf"  \draw[thick,black] plot coordinates {{{pts_U}}};",
        r"  \node[above] at (2.40,2.75) {Feedback drive $u_{k}$ (on at $160$ ms)};",
        r"\end{scope}",
        r"\end{tikzpicture}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


def emit_phase_tikz():
    adv = solve_phase_steering(0.75)
    dly = solve_phase_steering(2.5)

    def txL(t):
        return (t / adv["T"]) * 4.4

    def uyL(u):
        return (u / 0.62) * 2.5

    def txR(t):
        return (t / dly["T"]) * 4.4

    def uyR(u):
        return 2.45 + (u / 0.56) * 2.25

    idx = np.linspace(0, len(adv["th"]) - 1, 140, dtype=int)
    pts_opt = " ".join(f"({txL(adv['t'][i]):.3f},{uyL(adv['u'][i]):.3f})" for i in idx)
    pts_lin = " ".join(f"({txL(adv['t1'][i]):.3f},{uyL(adv['c1'] * (1.0 - np.cos(adv['th'][i]))):.3f})" for i in idx)
    pts_dly = " ".join(f"({txR(dly['t'][i]):.3f},{uyR(dly['u'][i]):.3f})" for i in idx)

    lines = [
        r"\begin{tikzpicture}[line cap=round,line join=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.85,-0.55) rectangle (10.55,3.40);",
        # Left panel: 25% spike advance
        r"\begin{scope}",
        r"  \draw[->] (0,0) -- (4.65,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,2.75) node[above] {$u(t)$};",
        rf"  \draw ({txL(adv['T']/2):.3f},0) -- ({txL(adv['T']/2):.3f},-0.05) node[below] {{$0.75\pi$}};",
        rf"  \draw (4.400,0) -- (4.400,-0.05) node[below] {{$1.5\pi$}};",
        rf"  \draw (0,{uyL(0.25):.3f}) -- (-0.05,{uyL(0.25):.3f}) node[left] {{$0.25$}};",
        rf"  \draw (0,{uyL(0.50):.3f}) -- (-0.05,{uyL(0.50):.3f}) node[left] {{$0.50$}};",
        rf"  \draw[black!55,densely dotted,thick] (0,{uyL(adv['u0']):.3f}) -- (4.400,{uyL(adv['u0']):.3f});",
        rf"  \draw[thick,densely dashed,black!70] plot coordinates {{{pts_lin}}};",
        rf"  \draw[thick,black] plot coordinates {{{pts_opt}}};",
        r"  \node[above] at (2.40,2.75) {Spike advance ($T=0.75\,T_{0}$)};",
        r"\end{scope}",
        # Right panel: 150% strong spike delay
        r"\begin{scope}[xshift=5.55cm]",
        r"  \draw[->] (0,2.45) -- (4.65,2.45) node[right] {$t$};",
        r"  \draw[->] (0,0.05) -- (0,2.75) node[above] {$u(t)$};",
        rf"  \draw (2.200,2.45) -- (2.200,2.40) node[below] {{$2.5\pi$}};",
        rf"  \draw (4.400,2.45) -- (4.400,2.40) node[below] {{$5\pi$}};",
        rf"  \draw (0,{uyR(-0.25):.3f}) -- (-0.05,{uyR(-0.25):.3f}) node[left] {{$-0.25$}};",
        rf"  \draw (0,{uyR(-0.50):.3f}) -- (-0.05,{uyR(-0.50):.3f}) node[left] {{$-0.50$}};",
        rf"  \draw[thick,black] plot coordinates {{{pts_dly}}};",
        r"  \node[above] at (2.40,2.75) {Strong spike delay ($T=2.5\,T_{0}$)};",
        r"\end{scope}",
        r"\end{tikzpicture}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


def _emit_vec4_fn(name, rows, digits=4):
    def fmt(r):
        return f"vec4({r[0]:.{digits}f},{r[1]:.{digits}f},{r[2]:.{digits}f},{r[3]:.{digits}f})"

    def build_tree(lo, hi):
        if hi - lo <= 3:
            parts = [f"if(i=={k})return {fmt(rows[k])};" for k in range(lo, hi)]
            parts.append(f"return {fmt(rows[hi])};")
            return " ".join(parts)
        mid = (lo + hi) // 2
        return f"if(i<={mid}){{{build_tree(lo, mid)}}}else{{{build_tree(mid + 1, hi)}}}"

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

    lines = [f"vec4 {name}(int i){{"]
    lines.extend(build_lines(0, len(rows) - 1, 0))
    lines.append("}")
    return "\n".join(lines)


def emit_wclqr_shader():
    ts, Xt, Xh, U, _ = simulate_wc_closed_loop()
    idx = np.linspace(0, len(ts) - 1, 200, dtype=int)
    rows = [(float(Xt[i, 0]), float(Xt[i, 1]), float(Xh[i, 1]), float(U[i])) for i in idx]
    print(_emit_vec4_fn("wcK", rows, digits=4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--fig", choices=["wclqr", "phase"])
    ap.add_argument("--shader", choices=["wclqr"])
    args = ap.parse_args()
    if args.check:
        run_check()
    if args.fig == "wclqr":
        emit_wclqr_tikz()
    elif args.fig == "phase":
        emit_phase_tikz()
    if args.shader == "wclqr":
        emit_wclqr_shader()
    if not (args.check or args.fig or args.shader):
        ap.error("specify --check, --fig, or --shader")


if __name__ == "__main__":
    main()
