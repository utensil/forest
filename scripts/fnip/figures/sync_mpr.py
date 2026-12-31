#!/usr/bin/env python3
"""Reproducible numerics, TikZ figures, and shader knots for FNIP Chapter 8
(weak coupling phase reduction and exact QIF Lorentzian mean-field equations).

Usage:
  uv run --with numpy --with scipy python3 scripts/fnip/figures/sync_mpr.py --check
  uv run --with numpy --with scipy python3 scripts/fnip/figures/sync_mpr.py --fig coupling
  uv run --with numpy --with scipy python3 scripts/fnip/figures/sync_mpr.py --fig mpr
  uv run --with numpy --with scipy python3 scripts/fnip/figures/sync_mpr.py --shader mpr
"""

import argparse
import math
import sys

import numpy as np
from scipy.integrate import solve_ivp
from scipy.linalg import eigvals
from scipy.optimize import brentq


# ---------------------------------------------------------------------------
# Part 1: Weak coupling Class I vs Class II (periodicized exponential synapse)
# ---------------------------------------------------------------------------

TAU_SYN = 0.3
G_EXC = 1.0


def h_class1(phi, tau=TAU_SYN, g=G_EXC):
    return (g / (2.0 * np.pi)) * (1.0 - (np.cos(phi) + tau * np.sin(phi)) / (1.0 + tau * tau))


def h_class2(phi, tau=TAU_SYN, g=G_EXC):
    return (g / (2.0 * np.pi)) * ((np.sin(phi) - tau * np.cos(phi)) / (1.0 + tau * tau))


def dphi_dt_class1(phi, tau=TAU_SYN, g=G_EXC):
    # dphi/dt = eps * (H(-phi) - H(phi)) = -2 eps H_o(phi)
    return h_class1(-phi, tau, g) - h_class1(phi, tau, g)


def dphi_dt_class2(phi, tau=TAU_SYN, g=G_EXC):
    return h_class2(-phi, tau, g) - h_class2(phi, tau, g)


# ---------------------------------------------------------------------------
# Part 2: Exact Montbrio-Pazo-Roxin (2015) QIF Lorentzian mean field
# ---------------------------------------------------------------------------

ETA_BAR = -5.0
J_SYN = 15.0
DELTA = 1.0
PULSE_AMP = 3.5
PULSE_T0 = 4.0
PULSE_T1 = 9.0
T_END = 22.0


def input_pulse(t):
    return PULSE_AMP if (PULSE_T0 <= t <= PULSE_T1) else 0.0


def mpr_rhs(t, y):
    r, v = y
    dr = DELTA / np.pi + 2.0 * r * v
    dv = v * v + ETA_BAR + J_SYN * r + input_pulse(t) - (np.pi * r) ** 2
    return [dr, dv]


def mpr_equilibria():
    def eq_f(r):
        return (DELTA / (2.0 * np.pi * r)) ** 2 + ETA_BAR + J_SYN * r - (np.pi * r) ** 2

    r_low = brentq(eq_f, 0.01, 0.20)
    r_mid = brentq(eq_f, 0.20, 0.70)
    r_high = brentq(eq_f, 0.70, 2.00)
    out = []
    for r_eq in (r_low, r_mid, r_high):
        v_eq = -DELTA / (2.0 * np.pi * r_eq)
        jac = np.array([[2.0 * v_eq, 2.0 * r_eq], [J_SYN - 2.0 * (np.pi ** 2) * r_eq, 2.0 * v_eq]])
        ev = eigvals(jac)
        w = np.pi * r_eq + 1j * v_eq
        zeta = (1.0 - np.conj(w)) / (1.0 + np.conj(w))
        out.append((r_eq, v_eq, ev, zeta))
    return out


def solve_mpr_ode(n_eval=2201):
    eqs = mpr_equilibria()
    r0, v0 = eqs[0][0], eqs[0][1]
    ts = np.linspace(0.0, T_END, n_eval)
    sol = solve_ivp(mpr_rhs, [0.0, T_END], [r0, v0], t_eval=ts, rtol=1e-10, atol=1e-12, max_step=0.02)
    return sol.t, sol.y[0], sol.y[1]


def _exact_qif_step(v_arr, inp, dt):
    v_new = np.empty_like(v_arr)
    spikes = 0.0
    pos = inp > 1e-12
    neg = inp < -1e-12
    zer = (~pos) & (~neg)
    if np.any(pos):
        a = np.sqrt(inp[pos])
        u0 = np.arctan(v_arr[pos] / a)
        u1 = u0 + a * dt
        spikes += float(np.sum(np.floor((u1 + 0.5 * np.pi) / np.pi)))
        u1_wrap = (u1 + 0.5 * np.pi) % np.pi - 0.5 * np.pi
        v_new[pos] = a * np.tan(u1_wrap)
    if np.any(neg):
        b = np.sqrt(-inp[neg])
        vn = v_arr[neg]
        th = np.tanh(b * dt)
        p1 = vn - b * th
        q1 = 1.0 - (vn / b) * th
        spikes += float(np.sum((vn > b) & (q1 <= 0.0)))
        v_new[neg] = p1 / np.where(np.abs(q1) < 1e-14, 1e-14, q1)
    if np.any(zer):
        vz = v_arr[zer]
        q1 = 1.0 - vz * dt
        spikes += float(np.sum((vz > 0.0) & (q1 <= 0.0)))
        v_new[zer] = vz / np.where(np.abs(q1) < 1e-14, 1e-14, q1)
    return v_new, spikes


def simulate_qif_network(n_neurons=10000, dt=1e-3, seed=7):
    eqs = mpr_equilibria()
    r0 = eqs[0][0]
    rng = np.random.default_rng(seed)
    k_idx = np.arange(1, n_neurons + 1)
    eta_j = ETA_BAR + DELTA * np.tan(np.pi * (k_idx - 0.5) / n_neurons - 0.5 * np.pi)
    i0 = eta_j + J_SYN * r0
    v_arr = np.where(
        i0 < 0.0,
        -np.sqrt(np.maximum(-i0, 0.0)),
        np.sqrt(np.maximum(i0, 0.0)) * np.tan(rng.uniform(-0.5 * np.pi, 0.5 * np.pi, n_neurons)),
    )
    n_steps = int(round(T_END / dt))
    r_hist = np.zeros(n_steps)
    v_hist = np.zeros(n_steps)
    r_prev = r0
    for step in range(n_steps):
        t_now = step * dt
        inp = eta_j + J_SYN * r_prev + input_pulse(t_now)
        v_arr, sp = _exact_qif_step(v_arr, inp, dt)
        r_prev = sp / (n_neurons * dt)
        z_pop = np.mean((1.0 + 1j * v_arr) / (1.0 - 1j * v_arr))
        w_bar = (1.0 - z_pop) / (1.0 + z_pop)
        r_hist[step] = np.real(w_bar) / np.pi
        v_hist[step] = -np.imag(w_bar)
    ts = np.arange(n_steps) * dt
    return ts, r_hist, v_hist


def run_check():
    # 1. Exact QIF/theta radian-phase PRC check
    i_val = 1.0
    for psi in (0.3, 1.0, 2.5, 5.0):
        dv_dpsi = math.sqrt(i_val) / (2.0 * math.sin(0.5 * psi) ** 2)
        z_num = 1.0 / dv_dpsi
        z_ana = (1.0 - math.cos(psi)) / math.sqrt(i_val)
        assert abs(z_num - z_ana) < 1e-13

    # 2. FFT vs exact closed-form H(phi) for Class I and Class II
    n_th = 4096
    th = np.linspace(0.0, 2.0 * np.pi, n_th, endpoint=False)
    s_exp = np.exp(-th / TAU_SYN) / (TAU_SYN * (1.0 - np.exp(-2.0 * np.pi / TAU_SYN)))
    h1_fft = np.fft.irfft(np.conj(np.fft.rfft(1.0 - np.cos(th))) * np.fft.rfft(s_exp), n=n_th) / n_th
    h2_fft = np.fft.irfft(np.conj(np.fft.rfft(-np.sin(th))) * np.fft.rfft(s_exp), n=n_th) / n_th
    e1 = float(np.max(np.abs(h1_fft - h_class1(th))))
    e2 = float(np.max(np.abs(h2_fft - h_class2(th))))
    assert e1 < 1e-3 and e2 < 1e-3
    hp1_0 = -G_EXC * TAU_SYN / (2.0 * np.pi * (1.0 + TAU_SYN ** 2))
    hp2_0 = +G_EXC / (2.0 * np.pi * (1.0 + TAU_SYN ** 2))
    assert hp1_0 < 0.0 and hp2_0 > 0.0

    # 3. MPR equilibria, eigenvalues, and N=10,000 QIF match
    eqs = mpr_equilibria()
    (r_lo, v_lo, ev_lo, z_lo), (r_md, v_md, ev_md, z_md), (r_hi, v_hi, ev_hi, z_hi) = eqs
    assert np.all(np.real(ev_lo) < 0.0)
    assert np.real(ev_md[0]) * np.real(ev_md[1]) < 0.0
    assert np.all(np.real(ev_hi) < 0.0) and abs(np.imag(ev_hi[0])) > 3.0

    t_ode, r_ode, v_ode = solve_mpr_ode()
    t_qif, r_qif, v_qif = simulate_qif_network()
    r_ode_i = np.interp(t_qif, t_ode, r_ode)
    v_ode_i = np.interp(t_qif, t_ode, v_ode)
    rms_r = float(np.sqrt(np.mean((r_qif - r_ode_i) ** 2)))
    rms_v = float(np.sqrt(np.mean((v_qif - v_ode_i) ** 2)))
    assert rms_r < 0.05 and rms_v < 0.10

    print(f"PRC check ok; FFT errs: class1={e1:.2e}, class2={e2:.2e}; H1'(0)={hp1_0:+.4f}, H2'(0)={hp2_0:+.4f}")
    print(f"MPR low=({r_lo:.4f},{v_lo:.4f}), saddle=({r_md:.4f},{v_md:.4f}), high=({r_hi:.4f},{v_hi:.4f}) eigs={ev_hi[0]:.3f}")
    print(f"QIF N=10000 vs ODE: rms(r)={rms_r:.4f}, rms(v)={rms_v:.4f}, peak ODE={np.max(r_ode):.4f}, QIF={np.max(r_qif):.4f}")

    # 4. Slow-synapse adiabatic reduction to Wilson-Cowan-type rate equations (fnip-0238)
    def phi_qif(u, d=1.0):
        return (1.0 / np.pi) * np.sqrt(0.5 * (u + np.sqrt(u * u + d * d)))

    def v_qif(u, d=1.0):
        return -np.sqrt(0.5 * (-u + np.sqrt(u * u + d * d)))

    # 4a. Exact steady-state residuals, left-half-plane eigenvalues, and cusp slope
    for u_val in np.linspace(-10.0, 10.0, 21):
        r_s, v_s = phi_qif(u_val, 1.0), v_qif(u_val, 1.0)
        assert abs(1.0 / np.pi + 2.0 * r_s * v_s) < 1e-14
        assert abs(v_s * v_s + u_val - (np.pi * r_s) ** 2) < 1e-14
        ev_fast = eigvals(np.array([[2.0 * v_s, 2.0 * r_s], [-2.0 * (np.pi ** 2) * r_s, 2.0 * v_s]]))
        assert np.allclose(sorted(ev_fast.real), [2.0 * v_s, 2.0 * v_s], atol=1e-12)
        assert v_s < 0.0
    j_cusp = (4.0 * math.sqrt(2.0) * math.pi) / (3.0 ** 0.75)
    u_inf = 1.0 / math.sqrt(3.0)
    slope_fd = (phi_qif(u_inf + 1e-6) - phi_qif(u_inf - 1e-6)) / 2e-6
    assert abs(1.0 / slope_fd - j_cusp) < 1e-7

    # 4b. 3D Routh-Hurwitz positivity for purely excitatory 1-pop exponential synapse (fnip-0223)
    for j_pos in (0.0, 5.0, 15.0):
        for eps_rh in (0.02, 0.2, 1.0, 5.0):
            for r_rh in (0.1, 0.5, 1.5):
                v_rh = -1.0 / (2.0 * np.pi * r_rh)
                rh = -16.0 * v_rh * (v_rh ** 2 + (np.pi * r_rh) ** 2) + 16.0 * (v_rh ** 2) * eps_rh - 4.0 * v_rh * (eps_rh ** 2) + 2.0 * r_rh * j_pos * eps_rh
                jac3 = np.array([
                    [2.0 * v_rh, 2.0 * r_rh, 0.0],
                    [-2.0 * (np.pi ** 2) * r_rh, 2.0 * v_rh, j_pos],
                    [eps_rh, 0.0, -eps_rh],
                ])
                poly = np.poly(jac3)  # [1, a2, a1, a0]
                rh_jac = poly[1] * poly[2] - poly[3]
                assert abs(rh - rh_jac) < 1e-10 and rh > 0.0

    # 4c. 1-pop O(eps) Fenichel convergence under smooth slow-time drive I(tau) = 1.2 sin(tau)
    s0 = 0.05
    for _ in range(60):
        s0 = phi_qif(-2.0 + 10.0 * s0, 1.0)
    u0 = -2.0 + 10.0 * s0
    tau_grid = np.linspace(0.0, 8.0, 401)
    sr_1p = solve_ivp(lambda tau, y: [-y[0] + phi_qif(-2.0 + 10.0 * y[0] + 1.2 * np.sin(tau), 1.0)],
                      [0.0, 8.0], [s0], method="Radau", t_eval=tau_grid, rtol=1e-9, atol=1e-11)
    errs_1p = []
    for tau_s in (10.0, 50.0):
        eps_s = 1.0 / tau_s
        def rhs_1p(tau, y):
            r, v, s = y
            u = -2.0 + 10.0 * s + 1.2 * np.sin(tau)
            return [(1.0 / np.pi + 2.0 * r * v) / eps_s, (v * v + u - (np.pi * r) ** 2) / eps_s, -s + r]
        sf_1p = solve_ivp(rhs_1p, [0.0, 8.0], [phi_qif(u0, 1.0), v_qif(u0, 1.0), s0],
                          method="Radau", t_eval=tau_grid, rtol=1e-9, atol=1e-11)
        errs_1p.append(float(np.max(np.abs(sf_1p.y[2] - sr_1p.y[0]))))
    assert errs_1p[1] < 0.25 * errs_1p[0] and errs_1p[1] < 2e-4

    # 4d. 2-pop E-I oscillatory limit cycle persistence (JEE = 22 > 2 * J_cusp = 15.5924)
    j_ee, j_ei, j_ie, j_ii = 22.0, 20.0, 20.0, 0.0
    e_e, e_i = -1.01, -5.78
    tau_ei = np.linspace(0.0, 15.0, 751)
    sr_ei = solve_ivp(lambda tau, y: [-y[0] + phi_qif(e_e + j_ee * y[0] - j_ei * y[1]),
                                      -y[1] + phi_qif(e_i + j_ie * y[0] - j_ii * y[1])],
                      [0.0, 15.0], [0.35, 0.20], method="Radau", t_eval=tau_ei, rtol=1e-9, atol=1e-11)
    amp_red = float(np.ptp(sr_ei.y[0, 300:]))
    eps_ei = 1.0 / 50.0
    u_e0, u_i0 = e_e + j_ee * 0.35 - j_ei * 0.20, e_i + j_ie * 0.35 - j_ii * 0.20
    y0_ei = [phi_qif(u_e0), v_qif(u_e0), phi_qif(u_i0), v_qif(u_i0), 0.35, 0.20]
    def rhs_ei(tau, y):
        re, ve, ri, vi, se, si = y
        ue = e_e + j_ee * se - j_ei * si
        ui = e_i + j_ie * se - j_ii * si
        return [(1.0 / np.pi + 2.0 * re * ve) / eps_ei, (ve * ve + ue - (np.pi * re) ** 2) / eps_ei,
                (1.0 / np.pi + 2.0 * ri * vi) / eps_ei, (vi * vi + ui - (np.pi * ri) ** 2) / eps_ei,
                -se + re, -si + ri]
    sf_ei = solve_ivp(rhs_ei, [0.0, 15.0], y0_ei, method="Radau", t_eval=tau_ei, rtol=1e-9, atol=1e-11)
    amp_full = float(np.ptp(sf_ei.y[4, 300:]))
    assert amp_red > 0.25 and abs(amp_full - amp_red) < 0.015

    print(f"Slow-synapse reduction ok: J_cusp={j_cusp:.4f}, 1-pop err(tau=10,50)=({errs_1p[0]:.5f},{errs_1p[1]:.5f}), 2-pop amp(red,full)=({amp_red:.3f},{amp_full:.3f})")
    print("sync_mpr.py --check OK")


def emit_coupling_tikz():
    phis = np.linspace(-np.pi, np.pi, 161)
    y1 = dphi_dt_class1(phis)
    y2 = dphi_dt_class2(phis)

    def px(phi):
        return (phi + np.pi) / (2.0 * np.pi) * 6.4

    def py(val):
        return 1.55 + (val / 0.34) * 1.35

    def pts(xs, ys):
        return " ".join(f"({px(x):.3f},{py(y):.3f})" for x, y in zip(xs, ys))

    lines = [
        r"\begin{tikzpicture}[line cap=round,line join=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.95,-0.45) rectangle (7.65,3.60);",
        r"  \draw[->] (-0.15,1.55) -- (6.75,1.55) node[right] {$\phi$};",
        r"  \draw[->] (3.20,0.05) -- (3.20,3.10) node[above] {$-2H_{o}(\phi)$};",
        rf"  \draw ({px(-np.pi):.3f},1.55) -- ({px(-np.pi):.3f},1.47) node[below] {{$-\pi$}};",
        rf"  \draw ({px(-0.5*np.pi):.3f},1.55) -- ({px(-0.5*np.pi):.3f},1.63) node[above] {{$-\pi/2$}};",
        rf"  \draw ({px(0.5*np.pi):.3f},1.55) -- ({px(0.5*np.pi):.3f},1.47) node[below] {{$\pi/2$}};",
        rf"  \draw ({px(np.pi):.3f},1.55) -- ({px(np.pi):.3f},1.47) node[below] {{$\pi$}};",
        rf"  \draw (3.20,{py(0.2):.3f}) -- (3.28,{py(0.2):.3f}) node[right] {{$0.2$}};",
        rf"  \draw (3.20,{py(-0.2):.3f}) -- (3.12,{py(-0.2):.3f}) node[left] {{$-0.2$}};",
        rf"  \draw[thick,black] plot coordinates {{{pts(phis, y1)}}};",
        rf"  \draw[thick,densely dashed,black!70] plot coordinates {{{pts(phis, y2)}}};",
        rf"  \fill[black] ({px(np.pi):.3f},1.55) circle (2.1pt);",
        rf"  \fill[black] ({px(-np.pi):.3f},1.55) circle (2.1pt);",
        rf"  \fill[white] ({px(0.0):.3f},1.55) circle (2.1pt);",
        rf"  \draw[thick,black] ({px(0.0):.3f},1.55) circle (2.1pt);",
        r"  \node[anchor=west] at (4.15,2.18) {Class I (antiphase stable)};",
        r"  \node[anchor=east] at (2.85,2.92) {Class II (synchrony stable)};",
        r"\end{tikzpicture}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


def emit_mpr_tikz():
    t_ode, r_ode, _ = solve_mpr_ode(n_eval=1101)
    t_qif, r_qif, _ = simulate_qif_network()

    def tx(t):
        return (t / T_END) * 7.6

    def ry(r):
        return (r / 3.4) * 2.7

    # Dense sampling including local extrema of r_ode so all peaks render faithfully
    base_idx = np.linspace(0, len(t_ode) - 1, 280, dtype=int)
    ext_idx = np.where((np.diff(np.sign(np.diff(r_ode))) != 0) & (r_ode[1:-1] > 0.5))[0] + 1
    ode_idx = np.unique(np.concatenate([base_idx, ext_idx]))
    qif_idx = np.linspace(0, len(t_qif) - 1, 260, dtype=int)
    ode_pts = " ".join(f"({tx(t_ode[i]):.3f},{ry(r_ode[i]):.3f})" for i in ode_idx)
    qif_pts = " ".join(f"({tx(t_qif[i]):.3f},{ry(min(3.4, r_qif[i])):.3f})" for i in qif_idx)
    eqs = mpr_equilibria()
    r_hi = eqs[2][0]

    lines = [
        r"\begin{tikzpicture}[line cap=round,line join=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.80,-0.55) rectangle (8.35,3.45);",
        rf"  \fill[black!10] ({tx(PULSE_T0):.3f},0) rectangle ({tx(PULSE_T1):.3f},2.70);",
        r"  \draw[->] (0,0) -- (7.95,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,2.95) node[above] {$r(t)$};",
        rf"  \draw ({tx(5):.3f},0) -- ({tx(5):.3f},-0.06) node[below] {{$5$}};",
        rf"  \draw ({tx(10):.3f},0) -- ({tx(10):.3f},-0.06) node[below] {{$10$}};",
        rf"  \draw ({tx(15):.3f},0) -- ({tx(15):.3f},-0.06) node[below] {{$15$}};",
        rf"  \draw ({tx(20):.3f},0) -- ({tx(20):.3f},-0.06) node[below] {{$20$}};",
        rf"  \draw (0,{ry(1.0):.3f}) -- (-0.06,{ry(1.0):.3f}) node[left] {{$1$}};",
        rf"  \draw (0,{ry(2.0):.3f}) -- (-0.06,{ry(2.0):.3f}) node[left] {{$2$}};",
        rf"  \draw (0,{ry(3.0):.3f}) -- (-0.06,{ry(3.0):.3f}) node[left] {{$3$}};",
        rf"  \draw[black!45,densely dotted] (0,{ry(r_hi):.3f}) -- (7.60,{ry(r_hi):.3f});",
        rf"  \draw[thick,black] plot coordinates {{{ode_pts}}};",
        rf"  \draw[thick,densely dashed,black!65] plot coordinates {{{qif_pts}}};",
        rf"  \node[above] at ({tx(6.5):.3f},2.68) {{pulse $I=3.5$}};",
        rf"  \node[anchor=west] at (5.20,{ry(r_hi)+0.30:.3f}) {{high focus $r^*\approx 1.031$}};",
        r"\end{tikzpicture}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


def mpr_shader_knots(n_knots=160):
    """Return n_knots arc-length-sampled (r, v, Re(zeta), Im(zeta)) knots plus pulse indices."""
    t_ode, r_ode, v_ode = solve_mpr_ode(n_eval=8801)
    dr = np.diff(r_ode) / 3.4
    dv = np.diff(v_ode) / 6.8
    dt = np.diff(t_ode)
    ds = np.sqrt(dr * dr + dv * dv) + 0.03 * dt
    s_cum = np.concatenate([[0.0], np.cumsum(ds)])
    s_grid = np.linspace(0.0, s_cum[-1], n_knots)
    ts = np.interp(s_grid, s_cum, t_ode)
    rs = np.interp(ts, t_ode, r_ode)
    vs = np.interp(ts, t_ode, v_ode)
    ws = np.pi * rs + 1j * vs
    zs = (1.0 - np.conj(ws)) / (1.0 + np.conj(ws))
    u_p0 = float(np.interp(PULSE_T0, ts, np.linspace(0.0, 1.0, n_knots)))
    u_p1 = float(np.interp(PULSE_T1, ts, np.linspace(0.0, 1.0, n_knots)))
    rows = [(float(r), float(v), float(np.real(z)), float(np.imag(z))) for r, v, z in zip(rs, vs, zs)]
    return rows, u_p0, u_p1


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


def emit_mpr_shader():
    rows, u_p0, u_p1 = mpr_shader_knots(160)
    print(f"// pulse_u: [{u_p0:.4f}, {u_p1:.4f}]")
    print(_emit_vec4_fn("mprK", rows, digits=4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--fig", choices=["coupling", "mpr"])
    ap.add_argument("--shader", choices=["mpr"])
    args = ap.parse_args()
    if args.check:
        run_check()
    if args.fig == "coupling":
        emit_coupling_tikz()
    elif args.fig == "mpr":
        emit_mpr_tikz()
    if args.shader == "mpr":
        emit_mpr_shader()
    if not (args.check or args.fig or args.shader):
        ap.error("specify --check, --fig, or --shader")


if __name__ == "__main__":
    main()
