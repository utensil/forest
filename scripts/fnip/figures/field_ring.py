#!/usr/bin/env python3
"""Reproducible numerics, TikZ figures, and shader knots for FNIP Chapter 10
(spatial neural fields, Turing wavenumber selection, and Amari ring attractors).

Usage:
  uv run --with numpy --with scipy python3 scripts/fnip/figures/field_ring.py --check
  uv run --with numpy --with scipy python3 scripts/fnip/figures/field_ring.py --fig turing
  uv run --with numpy --with scipy python3 scripts/fnip/figures/field_ring.py --fig ring
  uv run --with numpy --with scipy python3 scripts/fnip/figures/field_ring.py --shader ring
"""

import argparse
import math
import sys

import numpy as np
from scipy.optimize import brentq


# ---------------------------------------------------------------------------
# Part 1: Non-degenerate Difference-of-Gaussians Turing dispersion on R
# ---------------------------------------------------------------------------

A_E, SIG_E = 2.0, 0.5
A_I, SIG_I = 1.2, 1.2


def dog_what(k):
    return np.sqrt(2.0 * np.pi) * (
        A_E * SIG_E * np.exp(-0.5 * (SIG_E * k) ** 2) - A_I * SIG_I * np.exp(-0.5 * (SIG_I * k) ** 2)
    )


def dog_k_star():
    return math.sqrt(2.0 / (SIG_I ** 2 - SIG_E ** 2) * math.log((A_I * SIG_I ** 3) / (A_E * SIG_E ** 3)))


# ---------------------------------------------------------------------------
# Part 2: Amari ring neural field on S^1 = [-pi, pi)
# ---------------------------------------------------------------------------

W0, W1, THETA = -0.5, 1.2, 0.45
BETA_SIG = 120.0
NX = 256


def w_ring(x):
    return W0 + W1 * np.cos(x)


def W_cum(a):
    return W0 * a + W1 * np.sin(a)


def ring_bump_roots():
    a_max = math.acos(-W0 / W1)
    a_minus = brentq(lambda a: W_cum(a) - THETA, 1e-6, a_max)
    a_plus = brentq(lambda a: W_cum(a) - THETA, a_max, 2.0 * math.pi - a_max)
    lam_minus = 2.0 * w_ring(a_minus) / (w_ring(0.0) - w_ring(a_minus))
    lam_plus = 2.0 * w_ring(a_plus) / (w_ring(0.0) - w_ring(a_plus))
    return a_minus, a_max, a_plus, lam_minus, lam_plus


def _ring_grid():
    x_g = np.linspace(-np.pi, np.pi, NX, endpoint=False)
    dx = 2.0 * np.pi / NX
    x_k = np.linspace(0.0, 2.0 * np.pi, NX, endpoint=False)
    W_fft = np.fft.rfft(w_ring(x_k)) * dx
    return x_g, dx, W_fft


def _f_sig(u):
    return 1.0 / (1.0 + np.exp(-np.clip(BETA_SIG * (u - THETA), -60.0, 60.0)))


def sim_ring(u0, T=16.0, dt=0.02, cue_fn=None, record_every=0):
    x_g, dx, W_fft = _ring_grid()
    u = u0.copy()
    n_steps = int(round(T / dt))
    hist_t, hist_c, hist_w, hist_u = [], [], [], []
    for step in range(n_steps + 1):
        t_now = step * dt
        if record_every and (step % record_every == 0):
            f_u = _f_sig(u)
            ang = float(np.angle(np.sum(f_u * np.exp(1j * x_g))))
            wid = float(np.sum(u > THETA) * dx)
            hist_t.append(t_now)
            hist_c.append(ang)
            hist_w.append(wid)
            hist_u.append(u.copy())
        if step == n_steps:
            break
        I_ext = cue_fn(x_g, t_now) if cue_fn else 0.0
        conv = np.fft.irfft(W_fft * np.fft.rfft(_f_sig(u)), n=NX)
        u = u + dt * (-u + conv + I_ext)
    return u, np.array(hist_t), np.array(hist_c), np.array(hist_w), hist_u


def cue_shift_fn(x, t):
    # Brief localized cue centered at +1.1 rad on t in [3, 9]
    if 3.0 <= t <= 9.0:
        d = np.angle(np.exp(1j * (x - 1.1)))
        return 0.75 * np.exp(-0.5 * (d / 0.45) ** 2)
    return 0.0


def run_all_ring_demos():
    a_minus, a_max, a_plus, lam_minus, lam_plus = ring_bump_roots()
    x_g, dx, _ = _ring_grid()

    u_sub_0 = np.where(np.abs(x_g) < 0.40 * a_minus, 0.9, -0.3)
    u_sup_0 = np.where(np.abs(x_g) < 0.65 * a_minus, 0.9, -0.3)
    u_sub, t_s, _, w_sub, _ = sim_ring(u_sub_0, T=12.0, dt=0.02, record_every=5)
    u_sup, t_p, _, w_sup, _ = sim_ring(u_sup_0, T=15.0, dt=0.02, record_every=5)

    # Asymmetric drift check under I(x) = 0.03 sin(x)
    eps_i = 0.03
    u_drift, _, _, _, _ = sim_ring(u_sup, T=4.0, dt=0.02, cue_fn=lambda x, t: eps_i * np.sin(x))
    ang_drift = float(np.angle(np.sum(_f_sig(u_drift) * np.exp(1j * x_g))))
    c0 = eps_i * math.sin(0.5 * a_plus) / (w_ring(0.0) - w_ring(a_plus))
    ang_exact = 2.0 * math.atan(math.tanh(0.5 * c0 * 4.0))

    # Cue-driven shift & post-cue persistence over t in [0, 20] (cue active on [3, 9], off on [9, 20])
    u_mem, t_m, c_m, w_m, _ = sim_ring(u_sup, T=20.0, dt=0.02, cue_fn=cue_shift_fn, record_every=10)
    return {
        "roots": (a_minus, a_max, a_plus, lam_minus, lam_plus),
        "u_sub": u_sub,
        "u_sup": u_sup,
        "t_s": t_s,
        "w_sub": w_sub,
        "t_p": t_p,
        "w_sup": w_sup,
        "ang_drift": ang_drift,
        "ang_exact": ang_exact,
        "c0": c0,
        "t_m": t_m,
        "c_m": c_m,
        "w_m": w_m,
        "dx": dx,
    }


def run_check():
    k_s = dog_k_star()
    ks = np.linspace(0.0, 8.0, 8001)
    k_num = float(ks[np.argmax(dog_what(ks))])
    assert abs(k_s - k_num) < 2e-3
    w0_dog = float(dog_what(0.0))
    wk_dog = float(dog_what(k_s))
    beta_c = 1.0 / wk_dog
    assert w0_dog < 0.0 < wk_dog

    res = run_all_ring_demos()
    a_minus, a_max, a_plus, lam_minus, lam_plus = res["roots"]
    assert 0.0 < a_minus < a_max < a_plus < 2.0 * math.pi - a_max
    assert W_cum(a_max) > THETA and lam_minus > 0.0 and lam_plus < 0.0
    assert float(np.max(res["u_sub"])) < 1e-3
    w_settle = float(np.sum(res["u_sup"] > THETA) * res["dx"])
    assert abs(w_settle - a_plus) < 0.02
    assert abs(res["ang_drift"] - res["ang_exact"]) < 0.005

    # Persistence after cue turns off at t = 9 through t = 20
    t_m, c_m = res["t_m"], res["c_m"]
    c_t10 = float(np.interp(10.0, t_m, c_m))
    c_t20 = float(np.interp(20.0, t_m, c_m))
    assert c_t10 > 0.8 and abs(c_t20 - c_t10) < 0.01

    print(f"DoG Turing: w_hat(0)={w0_dog:.4f}, k*={k_s:.5f}, w_hat(k*)={wk_dog:.5f}, beta_c={beta_c:.5f}")
    print(f"Ring roots: a_-={a_minus:.5f} (lam={lam_minus:+.4f}), a_max={a_max:.5f}, a_+={a_plus:.5f} (lam={lam_plus:+.4f})")
    print(
        f"Ring PDE: sub max={np.max(res['u_sub']):.2e}, sup width={w_settle:.5f}, "
        f"drift={res['ang_drift']:.5f} vs {res['ang_exact']:.5f}, cue persist {c_t10:.4f}->{c_t20:.4f}"
    )
    print("field_ring.py --check OK")


def emit_turing_tikz():
    k_s = dog_k_star()
    beta_c = 1.0 / float(dog_what(k_s))
    ks = np.linspace(0.0, 5.5, 161)
    lam_c = -1.0 + beta_c * dog_what(ks)
    lam_hi = -1.0 + 1.35 * beta_c * dog_what(ks)

    def kx(k):
        return (k / 5.5) * 6.4

    def ly(l):
        return 1.85 + (l / 2.2) * 1.45

    pts_c = " ".join(f"({kx(k):.3f},{ly(l):.3f})" for k, l in zip(ks, lam_c))
    pts_hi = " ".join(f"({kx(k):.3f},{ly(l):.3f})" for k, l in zip(ks, lam_hi))

    lines = [
        r"\begin{tikzpicture}[line cap=round,line join=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.85,-0.35) rectangle (7.35,3.05);",
        r"  \draw[->] (0,1.85) -- (6.75,1.85) node[right] {$k$};",
        r"  \draw[->] (0,0.00) -- (0,2.55) node[above] {$\tau\lambda(k)$};",
        rf"  \draw ({kx(k_s):.3f},1.85) -- ({kx(k_s):.3f},1.78) node[below] {{$k_{{*}}\approx 1.89$}};",
        rf"  \draw ({kx(4.0):.3f},1.85) -- ({kx(4.0):.3f},1.78) node[below] {{$4$}};",
        rf"  \draw (0,{ly(-1.0):.3f}) -- (-0.06,{ly(-1.0):.3f}) node[left] {{$-1$}};",
        rf"  \draw (0,{ly(-2.0):.3f}) -- (-0.06,{ly(-2.0):.3f}) node[left] {{$-2$}};",
        rf"  \draw[thick,black] plot coordinates {{{pts_hi}}};",
        rf"  \draw[thick,densely dashed,black!70] plot coordinates {{{pts_c}}};",
        rf"  \fill[black] ({kx(k_s):.3f},1.85) circle (1.9pt);",
        r"  \node[anchor=west] at (3.25,2.30) {$\beta = 1.35\,\beta_{c}$ (band unstable)};",
        r"  \node[anchor=west] at (3.10,0.65) {$\beta = \beta_{c}\approx 0.753$ (critical)};",
        r"\end{tikzpicture}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


def emit_ring_tikz():
    res = run_all_ring_demos()
    a_minus, a_max, a_plus, _, _ = res["roots"]
    a_grid = np.linspace(0.0, 2.25, 121)
    W_vals = W_cum(a_grid)

    def ax(a):
        return (a / 2.25) * 4.4

    def wy(w):
        return 0.70 + (w / 0.70) * 1.95

    pts_W = " ".join(f"({ax(a):.3f},{wy(w):.3f})" for a, w in zip(a_grid, W_vals))

    t_m, c_m, w_m = res["t_m"], res["c_m"], res["w_m"]

    def tx(t):
        return (t / 20.0) * 4.4

    def cy(val):
        return (val / 2.05) * 2.55

    pts_c = " ".join(f"({tx(t):.3f},{cy(c):.3f})" for t, c in zip(t_m, c_m))
    pts_w = " ".join(f"({tx(t):.3f},{cy(w):.3f})" for t, w in zip(t_m, w_m))

    lines = [
        r"\begin{tikzpicture}[line cap=round,line join=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.85,-0.55) rectangle (10.55,3.20);",
        # Left panel: W(a) = theta
        r"\begin{scope}",
        r"  \draw[->] (0,0.70) -- (4.65,0.70) node[right] {$a$};",
        r"  \draw[->] (0,0.00) -- (0,2.75) node[above] {$W(a)$};",
        rf"  \draw ({ax(a_minus):.3f},0.70) -- ({ax(a_minus):.3f},0.64) node[below] {{$a_{{-}}$}};",
        rf"  \draw ({ax(a_plus):.3f},0.70) -- ({ax(a_plus):.3f},0.64) node[below] {{$a_{{+}}$}};",
        rf"  \draw (0,{wy(THETA):.3f}) -- (-0.05,{wy(THETA):.3f}) node[left] {{$\theta$}};",
        rf"  \draw[black!55,densely dotted] (0,{wy(THETA):.3f}) -- (4.40,{wy(THETA):.3f});",
        rf"  \draw[thick,black] plot coordinates {{{pts_W}}};",
        rf"  \fill[white] ({ax(a_minus):.3f},{wy(THETA):.3f}) circle (2.0pt);",
        rf"  \draw[thick,black] ({ax(a_minus):.3f},{wy(THETA):.3f}) circle (2.0pt);",
        rf"  \fill[black] ({ax(a_plus):.3f},{wy(THETA):.3f}) circle (2.0pt);",
        r"  \node[above] at (2.20,2.60) {Bump widths $W(a)=\theta$};",
        r"\end{scope}",
        # Right panel: cue shift and persistence
        r"\begin{scope}[xshift=5.55cm]",
        rf"  \fill[black!10] ({tx(3.0):.3f},0) rectangle ({tx(9.0):.3f},2.55);",
        r"  \draw[->] (0,0) -- (4.65,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,2.75) node[above] {$x_{c},a$};",
        rf"  \draw ({tx(10):.3f},0) -- ({tx(10):.3f},-0.05) node[below] {{$10$}};",
        rf"  \draw ({tx(20):.3f},0) -- ({tx(20):.3f},-0.05) node[below] {{$20$}};",
        rf"  \draw (0,{cy(1.0):.3f}) -- (-0.05,{cy(1.0):.3f}) node[left] {{$1.0$}};",
        rf"  \draw (0,{cy(a_plus):.3f}) -- (-0.05,{cy(a_plus):.3f}) node[left] {{$a_{{+}}$}};",
        rf"  \draw[black!45,densely dotted] (0,{cy(a_plus):.3f}) -- (4.40,{cy(a_plus):.3f});",
        rf"  \draw[thick,black] plot coordinates {{{pts_c}}};",
        rf"  \draw[thick,densely dashed,black!65] plot coordinates {{{pts_w}}};",
        rf"  \node[above] at ({tx(6.0):.3f},2.58) {{cue}};",
        r"  \node[above] at (3.20,2.60) {Angle $x_{c}(t)$ and width};",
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


def emit_ring_shader():
    res = run_all_ring_demos()
    t_m, c_m, w_m = res["t_m"], res["c_m"], res["w_m"]
    ts = np.linspace(0.0, 20.0, 64)
    cs = np.interp(ts, t_m, c_m)
    ws = np.interp(ts, t_m, w_m)
    rows = [(float(t), float(c), float(w), 1.0 if (3.0 <= t <= 9.0) else 0.0) for t, c, w in zip(ts, cs, ws)]
    print(_emit_vec4_fn("ringK", rows, digits=4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--fig", choices=["turing", "ring"])
    ap.add_argument("--shader", choices=["ring"])
    args = ap.parse_args()
    if args.check:
        run_check()
    if args.fig == "turing":
        emit_turing_tikz()
    elif args.fig == "ring":
        emit_ring_tikz()
    if args.shader == "ring":
        emit_ring_shader()
    if not (args.check or args.fig or args.shader):
        ap.error("specify --check, --fig, or --shader")


if __name__ == "__main__":
    main()
