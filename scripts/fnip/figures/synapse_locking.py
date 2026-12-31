#!/usr/bin/env python3
"""Reproducible numerics and static TikZ figure for FNIP Chapter 8 biological synapses
(conductance-based receptor kinetics, NMDA Mg2+ block, and Class II synaptic time-scale locking flip).

Usage:
  uv run --with numpy --with scipy python3 scripts/fnip/figures/synapse_locking.py --check
  uv run --with numpy --with scipy python3 scripts/fnip/figures/synapse_locking.py --fig synapses
"""

import argparse
import math
import sys

import numpy as np
from scipy.integrate import solve_ivp
from scipy.special import i0e


# ---------------------------------------------------------------------------
# Part 1: Two-state Markov receptor kinetics (Ermentrout & Terman §7.1)
# ---------------------------------------------------------------------------

RECEPTORS = {
    "AMPA": {"ar": 1.1, "ad": 0.19, "E": 0.0},
    "GABA_A": {"ar": 5.0, "ad": 0.18, "E": -75.0},
    "NMDA": {"ar": 0.072, "ad": 0.0066, "E": 0.0},
}
T_PULSE = 1.0  # ms square transmitter pulse
T_MAX = 1.0    # mM cleft transmitter concentration


def markov_pulse_response(t_arr, ar, ad, t_pulse=T_PULSE, t_max=T_MAX):
    """Exact piecewise-exponential response of ds/dt = ar*[T](1-s) - ad*s to [T]=t_max on [0, t_pulse]."""
    s_inf = ar * t_max / (ar * t_max + ad)
    tau_r = 1.0 / (ar * t_max + ad)
    s_end = s_inf * (1.0 - np.exp(-t_pulse / tau_r))
    out = np.zeros_like(t_arr, dtype=float)
    rise = (t_arr >= 0.0) & (t_arr <= t_pulse)
    decay = t_arr > t_pulse
    out[rise] = s_inf * (1.0 - np.exp(-t_arr[rise] / tau_r))
    out[decay] = s_end * np.exp(-ad * (t_arr[decay] - t_pulse))
    return out


def nmda_mg_block(v_mv, mg_mm=2.0):
    """Jahr-Stevens / Ermentrout-Terman Eq. (7.8) Mg2+ block B(V) (V in mV, [Mg2+] in mM)."""
    return 1.0 / (1.0 + np.exp(-0.062 * v_mv) * (mg_mm / 3.57))


# ---------------------------------------------------------------------------
# Part 2: Biexponential synaptic kernel & weak-coupling H_o(phi)
# ---------------------------------------------------------------------------

def h_odd_class1(phi, alpha_t, beta_t, i_eff=1.0):
    coeff = -(i_eff / (2.0 * np.pi)) * (alpha_t * beta_t * (alpha_t + beta_t)) / (
        (alpha_t ** 2 + 1.0) * (beta_t ** 2 + 1.0)
    )
    return coeff * np.sin(phi)


def h_odd_class2(phi, alpha_t, beta_t, q=0.0, i_eff=1.0):
    coeff = (i_eff / (2.0 * np.pi)) * (
        alpha_t * beta_t * (q * (alpha_t + beta_t) + alpha_t * beta_t - 1.0)
    ) / ((alpha_t ** 2 + 1.0) * (beta_t ** 2 + 1.0))
    return coeff * np.sin(phi)


def h_odd_prime0_class2(alpha_t, beta_t, q=0.0, i_eff=1.0):
    return (i_eff / (2.0 * np.pi)) * (
        alpha_t * beta_t * (q * (alpha_t + beta_t) + alpha_t * beta_t - 1.0)
    ) / ((alpha_t ** 2 + 1.0) * (beta_t ** 2 + 1.0))


def _smooth_spike_pulse(x, y, kappa=30.0):
    th = np.arctan2(y, x)
    return np.exp(kappa * (np.cos(th) - 1.0)) / (2.0 * np.pi * i0e(kappa))


def simulate_coupled_stuart_landau(alpha_t, beta_t, eps_c=0.08, phi0=1.2, t_end=3000.0):
    """Integrate two weakly coupled Class II Stuart-Landau oscillators (q=0, omega=1)
    with a two-stage excitatory biexponential synapse (u' = a(-u + P), s' = b(-s + u))."""
    def rhs(_t, z):
        x1, y1, x2, y2, u1, s1, u2, s2 = z
        r1sq = x1 * x1 + y1 * y1
        r2sq = x2 * x2 + y2 * y2
        dx1 = x1 - y1 - x1 * r1sq + eps_c * s2
        dy1 = x1 + y1 - y1 * r1sq
        dx2 = x2 - y2 - x2 * r2sq + eps_c * s1
        dy2 = x2 + y2 - y2 * r2sq
        du1 = alpha_t * (-u1 + _smooth_spike_pulse(x1, y1))
        ds1 = beta_t * (-s1 + u1)
        du2 = alpha_t * (-u2 + _smooth_spike_pulse(x2, y2))
        ds2 = beta_t * (-s2 + u2)
        return [dx1, dy1, dx2, dy2, du1, ds1, du2, ds2]

    z0 = [1.0, 0.0, math.cos(phi0), math.sin(phi0), 0.0, 0.0, 0.0, 0.0]
    sol = solve_ivp(rhs, [0.0, t_end], z0, rtol=1e-8, atol=1e-10)
    th1 = math.atan2(sol.y[1, -1], sol.y[0, -1])
    th2 = math.atan2(sol.y[3, -1], sol.y[2, -1])
    phi_end = (th2 - th1 + math.pi) % (2.0 * math.pi) - math.pi
    return abs(phi_end)


def run_check():
    # 1. Receptor kinetics & [0,1] invariance checks
    for name, p in RECEPTORS.items():
        ts = np.linspace(0.0, 200.0, 2001)
        s_tr = markov_pulse_response(ts, p["ar"], p["ad"])
        assert np.all((s_tr >= 0.0) & (s_tr <= 1.0))
        s_peak = float(np.max(s_tr))
        tau_r = 1.0 / (p["ar"] * T_MAX + p["ad"])
        tau_d = 1.0 / p["ad"]
        print(f"Receptor {name:6s}: s_peak(1ms)={s_peak:.3f}, tau_r={tau_r:.2f} ms, tau_d={tau_d:.1f} ms")

    # NMDA Mg2+ block check
    b_rest_2 = float(nmda_mg_block(-65.0, 2.0))
    b_dep_2 = float(nmda_mg_block(-10.0, 2.0))
    b_rest_1 = float(nmda_mg_block(-65.0, 1.0))
    assert 0.02 < b_rest_2 < 0.04 and 0.45 < b_dep_2 < 0.55 and b_rest_1 > b_rest_2
    print(f"NMDA B(V): [Mg2+]=2mM -> B(-65mV)={b_rest_2:.3f}, B(-10mV)={b_dep_2:.3f}; [Mg2+]=1mM -> B(-65mV)={b_rest_1:.3f}")

    # 2. Biexponential convolution integral check vs exact closed-form H_o(phi)
    phis = np.linspace(0.0, 2.0 * np.pi, 17)
    for alpha_t, beta_t in [(3.0, 1.5), (2.0, 0.5), (1.2, 0.35)]:
        t_int = np.linspace(0.0, 40.0 / min(alpha_t, beta_t), 120001)
        kern = (alpha_t * beta_t / (alpha_t - beta_t)) * (np.exp(-beta_t * t_int) - np.exp(-alpha_t * t_int))
        assert abs(float(np.trapezoid(kern, t_int)) - 1.0) < 1e-6

        def num_h(z_fn, phi_val):
            return (1.0 / (2.0 * np.pi)) * float(np.trapezoid(z_fn(t_int - phi_val) * kern, t_int))

        h1_odd_num = np.array([0.5 * (num_h(lambda th: 1.0 - np.cos(th), p) - num_h(lambda th: 1.0 - np.cos(th), -p)) for p in phis])
        err1 = float(np.max(np.abs(h1_odd_num - h_odd_class1(phis, alpha_t, beta_t))))
        assert err1 < 1e-10

        for q_val in (0.0, 0.5):
            h2_odd_num = np.array([
                0.5 * (num_h(lambda th: -np.sin(th) + q_val * np.cos(th), p) - num_h(lambda th: -np.sin(th) + q_val * np.cos(th), -p))
                for p in phis
            ])
            err2 = float(np.max(np.abs(h2_odd_num - h_odd_class2(phis, alpha_t, beta_t, q=q_val))))
            assert err2 < 1e-6

    # Check exact recovery of fnip-0220 instantaneous-rise limit (alpha_t -> inf, beta_t = 1/tau)
    tau_test = 0.3
    beta_lim = 1.0 / tau_test
    hp1_lim = -(beta_lim) / (2.0 * np.pi * (beta_lim ** 2 + 1.0))  # = -tau / (2*pi*(1+tau^2))
    hp2_lim = +(beta_lim ** 2) / (2.0 * np.pi * (beta_lim ** 2 + 1.0))  # = 1 / (2*pi*(1+tau^2))
    assert abs(h_odd_class1(np.pi / 2, 1e6, beta_lim) - hp1_lim) < 1e-6
    assert abs(h_odd_prime0_class2(1e6, beta_lim, q=0.0) - hp2_lim) < 1e-6

    # 3. Canonical Hopf gap-junction odd part independent of shear q
    th_g = np.linspace(0.0, 2.0 * np.pi, 4096, endpoint=False)
    for q_val in (0.0, 0.7, -1.5):
        v_hopf = np.cos(th_g)
        z_hopf = -np.sin(th_g) + q_val * np.cos(th_g)
        h_gap = np.fft.irfft(np.conj(np.fft.rfft(z_hopf)) * np.fft.rfft(v_hopf), n=len(th_g)) / len(th_g)
        h_gap_odd = 0.5 * (h_gap - h_gap[-np.arange(len(th_g)) % len(th_g)])
        assert float(np.max(np.abs(h_gap_odd - 0.5 * np.sin(th_g)))) < 1e-12

    # 4. Full 8D coupled Stuart-Landau + 2-stage biexponential synapse ODE flip across alpha_t*beta_t = 1
    phi_fast = simulate_coupled_stuart_landau(3.0, 1.5, phi0=1.2)
    phi_slow = simulate_coupled_stuart_landau(1.2, 0.35, phi0=1.2)
    assert phi_fast < 0.02 and abs(phi_slow - math.pi) < 0.05
    print(f"Full 8D Stuart-Landau ODE flip: fast (ab=4.50) |phi|={phi_fast:.4f}, slow (ab=0.42) |phi|={phi_slow:.4f}")
    print("synapse_locking.py --check OK")


def emit_synapses_tikz():
    # Panel A (left): AMPA, GABA_A, NMDA conductance traces s(t) on t in [0, 30] ms
    # Panel B (right): Class II locking slope H_o'(0) vs dimensionless decay rate beta_t for alpha_t = 2.0 (q=0 and q=-0.25)
    t_ms = np.linspace(0.0, 30.0, 121)
    s_ampa = markov_pulse_response(t_ms, 1.1, 0.19)
    s_gaba = markov_pulse_response(t_ms, 5.0, 0.18)
    s_nmda = markov_pulse_response(t_ms, 0.072, 0.0066)

    def px_a(t):
        return (t / 30.0) * 4.4

    def py_a(s):
        return s * 2.55

    def pts_a(xs, ys):
        return " ".join(f"({px_a(x):.3f},{py_a(y):.3f})" for x, y in zip(xs, ys))

    # Panel B: alpha_t = 2.0, beta_t in [0.05, 1.80]; zero crossing at beta* = 0.5 (q=0) and beta* = 6/7 (q=-0.25)
    alpha_plot = 2.0
    betas = np.linspace(0.05, 1.80, 141)
    sl_q0 = h_odd_prime0_class2(alpha_plot, betas, q=0.0, i_eff=1.0)
    sl_qneg = h_odd_prime0_class2(alpha_plot, betas, q=-0.25, i_eff=1.0)
    # Zero crossing for q=0: beta* = 1/alpha_plot = 0.50; for q=-0.25: -0.25*(2+b) + 2b - 1 = 0 => 1.75b = 1.5 => b = 6/7 = 0.8571!

    def px_b(b):
        return (b / 1.85) * 4.5

    def py_b(val):
        # val in [-0.045, +0.105] -> map to [0.0, 2.55]
        return ((val + 0.045) / 0.150) * 2.55

    def pts_b(xs, ys):
        return " ".join(f"({px_b(x):.3f},{py_b(y):.3f})" for x, y in zip(xs, ys))

    y0_b = py_b(0.0)
    b_star0 = 1.0 / alpha_plot
    b_star_neg = (1.0 + 0.25 * alpha_plot) / (alpha_plot - 0.25)

    lines = [
        r"\begin{tikzpicture}[line cap=round,line join=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.85,-0.55) rectangle (11.35,3.78);",
        r"  % Panel A: Receptor gating traces s(t) to 1 ms transmitter pulse",
        r"  \begin{scope}[shift={(0,0)}]",
        r"    \node[font=\footnotesize\bfseries] at (2.35,3.45) {Receptor gate $s(t)$ ($1\text{ ms}$ pulse)};",
        r"    \draw[->] (0,0) -- (4.65,0) node[right] {$t\text{ (ms)}$};",
        r"    \draw[->] (0,0) -- (0,2.75) node[above] {$s(t)$};",
        rf"    \draw ({px_a(10):.3f},0) -- ({px_a(10):.3f},-0.06) node[below] {{$10$}};",
        rf"    \draw ({px_a(20):.3f},0) -- ({px_a(20):.3f},-0.06) node[below] {{$20$}};",
        rf"    \draw ({px_a(30):.3f},0) -- ({px_a(30):.3f},-0.06) node[below] {{$30$}};",
        rf"    \draw (0,{py_a(0.5):.3f}) -- (-0.06,{py_a(0.5):.3f}) node[left] {{$0.5$}};",
        rf"    \draw (0,{py_a(1.0):.3f}) -- (-0.06,{py_a(1.0):.3f}) node[left] {{$1.0$}};",
        rf"    \draw[thick,teal!75!black] plot coordinates {{{pts_a(t_ms, s_ampa)}}};",
        rf"    \draw[thick,densely dashed,red!70!black] plot coordinates {{{pts_a(t_ms, s_gaba)}}};",
        rf"    \draw[thick,violet!75!black] plot coordinates {{{pts_a(t_ms, 5.0 * s_nmda)}}};",
        r"    \node[anchor=west,red!70!black,font=\scriptsize] at (0.85,2.30) {$\mathrm{GABA}_{A}$ ($\tau_{d}\approx 5.6\text{ ms}$)};",
        r"    \node[anchor=west,teal!75!black,font=\scriptsize] at (1.05,1.48) {$\mathrm{AMPA}$ ($\tau_{d}\approx 5.3\text{ ms}$)};",
        r"    \node[anchor=west,violet!75!black,font=\scriptsize] at (1.55,1.02) {$5\times\mathrm{NMDA}$ ($\tau_{d}\approx 151.5\text{ ms}$)};",
        r"  \end{scope}",
        r"  % Panel B: Class II locking slope H_o'(0) vs dimensionless synaptic decay rate",
        r"  \begin{scope}[shift={(5.85,0)}]",
        r"    \node[font=\footnotesize\bfseries] at (2.60,3.45) {Class II locking flip ($\tilde\alpha = 2$, $I_{0}>0$)};",
        rf"    \draw[black!35,densely dotted] (0,{y0_b:.3f}) -- (4.55,{y0_b:.3f});",
        r"    \draw[->] (0,0) -- (4.70,0) node[right] {$\tilde\beta$};",
        r"    \draw[->] (0,0) -- (0,2.75) node[above] {$H_{o}'(0)$};",
        rf"    \draw ({px_b(0.5):.3f},0) -- ({px_b(0.5):.3f},-0.06) node[below] {{$0.5$}};",
        rf"    \draw ({px_b(1.0):.3f},0) -- ({px_b(1.0):.3f},-0.06) node[below] {{$1.0$}};",
        rf"    \draw ({px_b(1.5):.3f},0) -- ({px_b(1.5):.3f},-0.06) node[below] {{$1.5$}};",
        rf"    \draw (0,{y0_b:.3f}) -- (-0.06,{y0_b:.3f}) node[left] {{$0$}};",
        rf"    \draw (0,{py_b(0.08):.3f}) -- (-0.06,{py_b(0.08):.3f}) node[left] {{$0.08$}};",
        rf"    \draw[thick,black] plot coordinates {{{pts_b(betas, sl_q0)}}};",
        rf"    \draw[thick,densely dashed,blue!70!black] plot coordinates {{{pts_b(betas, sl_qneg)}}};",
        rf"    \fill[black] ({px_b(b_star0):.3f},{y0_b:.3f}) circle (2.0pt);",
        rf"    \fill[blue!70!black] ({px_b(b_star_neg):.3f},{y0_b:.3f}) circle (2.0pt);",
        r"    \node[anchor=west,font=\scriptsize] at (1.55,2.28) {$q = 0$ (sync $\tilde\beta > 0.5$)};",
        r"    \node[anchor=west,blue!70!black,font=\scriptsize] at (2.55,0.52) {$q = -0.25$ ($\tilde\beta > 6 / 7$)};",
        r"    \node[anchor=west,font=\scriptsize,black!70] at (0.18,0.18) {antiphase ($H_{o}'(0) < 0$)};",
        r"  \end{scope}",
        r"\end{tikzpicture}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--fig", choices=["synapses"])
    args = ap.parse_args()
    if args.check:
        run_check()
    if args.fig == "synapses":
        emit_synapses_tikz()
    if not (args.check or args.fig):
        ap.error("specify --check or --fig")


if __name__ == "__main__":
    main()
