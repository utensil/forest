#!/usr/bin/env python3
"""Computed figures for the Ermentrout-Terman (5.2)-(5.3) square-wave burster
using Table 5.1 (p. 109) with the erratum g_KCa = 0.25 (printed value: 0.75).

Verification against the rendered book figures:
  - Fig. 5.4a (p. 108): left fold z = 0.367, upper Hopf z = 0.481, right fold z = 2.763
    (exact 3x scaling of the g_KCa = 0.75 values 0.122, 0.160, 0.921).
  - Fig. 5.4b (p. 108): at k_Ca = 1.0, periodic 4-spike bursting spanning z in [0.349, 0.648].
  - Fig. 5.12 (p. 120): k_Ca = 1.0 (periodic bursting), 1.225 (chaotic bursting),
    1.228 (chaotic spiking near transition), 1.3 (periodic tonic spiking).
  - Fig. 5.13 (p. 120): at k_Ca = 1.228, downward crossings of V = 0 stay at n ~ 0.35.

Modes:
  --fig zcurve      Fast-subsystem equilibrium curve + k_Ca = 1.0 burst (fnip-0122)
  --fig regimes     Four V(t) traces for k_Ca = 1.0, 1.225, 1.228, 1.3 (fnip-0143)
  --fig retmap      Poincare return map of [Ca] at V = 0 down-crossings, k_Ca = 1.228 (fnip-0134)
  --fig lyap        Benettin log-separation growth curves, periodic vs. chaotic (fnip-0149)
  --fig theta       Theta-neuron stroboscopic rotation number staircase for alpha = 0.6 (fnip-0160)
  --svg-sync PATH   Animated SVG: synchronized (z, V) Z-curve + V(t) burst (fnip-0122)
  --svg-3d PATH     Animated SVG: rotating 3D (z, n, V) bursting orbit (fnip-0122)
  --svg-cobweb PATH Animated SVG: chaotic spiking return-map jumps at k_Ca = 1.228 (fnip-0134)
  --check           Verify all numerical assertions without printing TikZ
"""

import argparse
import math
import sys

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

# Ermentrout & Terman Table 5.1 (p. 109), square-wave column, with g_KCa = 0.25
PARAMS = dict(
    V1=-1.2, V2=18.0, V3=12.0, V4=17.4,
    ECa=120.0, EK=-84.0, EL=-60.0,
    gK=8.0, gL=2.0, gCa=4.0, gKCa=0.25,
    Cm=1.0, Iapp=45.0,
    phi=4.6, eps=0.1, mu=0.02,
)


def minf(V):
    return 0.5 * (1.0 + np.tanh((V - PARAMS["V1"]) / PARAMS["V2"]))


def ninf(V):
    return 0.5 * (1.0 + np.tanh((V - PARAMS["V3"]) / PARAMS["V4"]))


def tau_n(V):
    return 1.0 / np.cosh((V - PARAMS["V3"]) / (2.0 * PARAMS["V4"]))


def dminf(V):
    return 0.5 / (PARAMS["V2"] * np.cosh((V - PARAMS["V1"]) / PARAMS["V2"]) ** 2)


def dninf(V):
    return 0.5 / (PARAMS["V4"] * np.cosh((V - PARAMS["V3"]) / PARAMS["V4"]) ** 2)


def rhs(t, y, k_ca):
    V, n, ca = y
    p = PARAMS
    ICa = p["gCa"] * minf(V) * (V - p["ECa"])
    z = ca / (ca + 1.0)
    IKCa = p["gKCa"] * z * (V - p["EK"])
    dV = (p["Iapp"] - p["gL"] * (V - p["EL"]) - p["gK"] * n * (V - p["EK"]) - ICa - IKCa) / p["Cm"]
    dn = p["phi"] * (ninf(V) - n) / tau_n(V)
    dca = p["eps"] * (-p["mu"] * ICa - k_ca * ca)
    return [dV, dn, dca]


def z_eq(V):
    p = PARAMS
    ICa = p["gCa"] * minf(V) * (V - p["ECa"])
    IK = p["gK"] * ninf(V) * (V - p["EK"])
    IL = p["gL"] * (V - p["EL"])
    return (p["Iapp"] - IL - IK - ICa) / (p["gKCa"] * (V - p["EK"]))


def fast_trace_det(V):
    p = PARAMS
    z = z_eq(V)
    dfV = (-p["gL"] - p["gK"] * ninf(V)
           - p["gCa"] * (dminf(V) * (V - p["ECa"]) + minf(V))
           - p["gKCa"] * z) / p["Cm"]
    dfn = -p["gK"] * (V - p["EK"]) / p["Cm"]
    dgV = p["phi"] * dninf(V) / tau_n(V)
    dgn = -p["phi"] / tau_n(V)
    return dfV + dgn, dfV * dgn - dfn * dgV


def landmarks():
    vs = np.linspace(-60.0, 30.0, 1800)
    dz = lambda v: (z_eq(v + 1e-6) - z_eq(v - 1e-6)) / 2e-6
    tr = lambda v: fast_trace_det(v)[0]
    folds, hopfs = [], []
    for i in range(len(vs) - 1):
        if dz(vs[i]) * dz(vs[i + 1]) < 0:
            vr = brentq(dz, vs[i], vs[i + 1])
            folds.append((vr, z_eq(vr)))
        if tr(vs[i]) * tr(vs[i + 1]) < 0:
            vr = brentq(tr, vs[i], vs[i + 1])
            _, dt = fast_trace_det(vr)
            if dt > 0:
                hopfs.append((vr, z_eq(vr), dt))
    return folds, hopfs


def integrate_regime(k_ca, t_end=600.0, t_burn=200.0, max_step=0.05, t_eval_dt=None):
    t_eval = np.arange(t_burn, t_end + 1e-9, t_eval_dt) if t_eval_dt else None
    if t_eval is not None:
        t_eval = t_eval[t_eval <= t_end]
    sol = solve_ivp(rhs, (0.0, t_end), [-30.0, 0.05, 0.6], args=(k_ca,),
                    method="DOP853", rtol=1e-9, atol=1e-11, max_step=max_step, t_eval=t_eval)
    mask = sol.t >= t_burn
    return sol.t[mask], sol.y[0, mask], sol.y[1, mask], sol.y[2, mask]


def down_crossings(t, V, n, ca, level=0.0):
    out = []
    for i in range(len(V) - 1):
        if V[i] >= level and V[i + 1] < level:
            a = (V[i] - level) / (V[i] - V[i + 1])
            out.append((t[i] + a * (t[i + 1] - t[i]),
                        n[i] + a * (n[i + 1] - n[i]),
                        ca[i] + a * (ca[i + 1] - ca[i])))
    return out


def burst_counts(crossings, gap=8.0):
    if not crossings:
        return []
    counts, cur = [], 1
    for i in range(1, len(crossings)):
        if crossings[i][0] - crossings[i - 1][0] > gap:
            counts.append(cur)
            cur = 1
        else:
            cur += 1
    counts.append(cur)
    return counts


def largest_lyap(k_ca, t_burn=200.0, t_run=400.0, dt_renorm=2.0, delta=1e-7):
    sol0 = solve_ivp(rhs, (0.0, t_burn), [-30.0, 0.05, 0.6], args=(k_ca,),
                     method="DOP853", rtol=1e-9, atol=1e-11, max_step=0.05)
    y = sol0.y[:, -1].copy()
    v = np.array([1.0, 0.0, 0.0])
    y2 = y + delta * v
    ts, logsum_hist = [0.0], [0.0]
    logsum = 0.0
    n_steps = int(t_run / dt_renorm)
    for k in range(1, n_steps + 1):
        s1 = solve_ivp(rhs, (0.0, dt_renorm), y, args=(k_ca,),
                       method="DOP853", rtol=1e-10, atol=1e-12, max_step=0.05)
        s2 = solve_ivp(rhs, (0.0, dt_renorm), y2, args=(k_ca,),
                       method="DOP853", rtol=1e-10, atol=1e-12, max_step=0.05)
        y = s1.y[:, -1]
        d = s2.y[:, -1] - y
        norm = np.linalg.norm(d)
        if norm == 0:
            break
        logsum += math.log(norm / delta)
        y2 = y + delta * (d / norm)
        ts.append(k * dt_renorm)
        logsum_hist.append(logsum)
    rate = logsum / (n_steps * dt_renorm)
    return rate, np.array(ts), np.array(logsum_hist)


def theta_avg_spikes(Tf, alpha=0.6, I=1.0, n_burn=300, n_iter=400):
    """Exact monotone lift average spike count per stimulus for the pulsed theta neuron."""
    rt = math.sqrt(I)
    u = 0.0
    u0 = 0.0
    for k in range(n_burn + n_iter):
        if k == n_burn:
            u0 = u
        u_pre = u + rt * Tf
        m = math.floor((u_pre + 0.5 * math.pi) / math.pi)
        u_rem = u_pre - m * math.pi
        if abs(u_rem - 0.5 * math.pi) < 1e-12 or abs(u_rem + 0.5 * math.pi) < 1e-12:
            u_post = u_rem
        else:
            u_post = math.atan((rt * math.tan(u_rem) + alpha) / rt)
        u = m * math.pi + u_post
    return (u - u0) / (n_iter * math.pi)


def coords(pairs):
    return " ".join(f"({x:.3f},{y:.3f})" for x, y in pairs)


def adaptive_thin(t, V, n, ca, dv_min=0.9, dt_max=0.45):
    """Preserve every spike peak/upstroke smoothly while keeping silent stretches compact."""
    keep = [0]
    last = 0
    for i in range(1, len(t) - 1):
        if abs(V[i] - V[last]) >= dv_min or (t[i] - t[last]) >= dt_max:
            keep.append(i)
            last = i
    if keep[-1] != len(t) - 1:
        keep.append(len(t) - 1)
    idx = np.array(keep, dtype=int)
    return t[idx], V[idx], n[idx], ca[idx]


def emit_zcurve():
    folds, hopfs = landmarks()
    v_fold_l, z_fold_l = folds[0]
    v_fold_r, z_fold_r = folds[1]
    v_hopf, z_hopf, _ = hopfs[0]

    vs_all = np.linspace(-48.0, 26.0, 600)
    z_all = np.array([z_eq(v) for v in vs_all])
    def seg(mask):
        raw = [(z_all[i], vs_all[i]) for i in range(len(vs_all)) if mask[i] and 0.0 <= z_all[i] <= 0.95]
        pts = raw[::max(1, len(raw) // 80)]
        if raw and pts[-1] != raw[-1]:
            pts.append(raw[-1])
        return pts

    low_a = seg(vs_all <= v_fold_l)
    mid_s = seg((vs_all >= v_fold_l) & (vs_all <= v_fold_r))
    t, V, n, ca = integrate_regime(1.0, t_end=450.0, t_burn=250.0, max_step=0.05, t_eval_dt=0.04)
    z_orb = ca / (ca + 1.0)
    i0 = int(np.argmin(z_orb[:1000]))
    i1 = i0 + 800 + int(np.argmin(z_orb[i0 + 800:i0 + 1600]))
    ts, Vs, _, cas = adaptive_thin(t[i0:i1 + 1], V[i0:i1 + 1], n[i0:i1 + 1], ca[i0:i1 + 1], dv_min=1.2, dt_max=0.6)
    z_sub = cas / (cas + 1.0)
    v_sub = Vs

    def x_of(z):
        return (z - 0.15) / 0.80 * 6.2

    def y_of(v):
        return (v + 48.0) / 76.0 * 4.0

    # Also build upper branch for V in [v_hopf, 24] (stable focus) and [v_fold_r, v_hopf] (unstable)
    vs_up = np.linspace(v_fold_r, 24.0, 400)
    z_up = np.array([z_eq(v) for v in vs_up])
    up_st = [(z_hopf, v_hopf)] + [(z_up[i], vs_up[i]) for i in range(len(vs_up)) if vs_up[i] > v_hopf and 0.15 <= z_up[i] <= 0.95]
    up_un = [(z_up[i], vs_up[i]) for i in range(len(vs_up)) if vs_up[i] < v_hopf and 0.15 <= z_up[i] <= 0.95] + [(z_hopf, v_hopf)]

    lines = [
        r"\begin{tikzpicture}[line cap=round,font=\small]",
        r"  \useasboundingbox (-0.95,-0.70) rectangle (6.80,4.55);",
        r"  \draw[->] (0,0) -- (6.35,0) node[right] {$z$};",
        r"  \draw[->] (0,0) -- (0,4.15) node[above] {$V$};",
    ]
    for zv, lab in ((0.2, "0.2"), (0.4, "0.4"), (0.6, "0.6"), (0.8, "0.8")):
        x = x_of(zv)
        lines.append(rf"  \draw ({x:.3f},0) -- ({x:.3f},-0.06) node[below] {{${lab}$}};")
    for vv, lab in ((-40, "-40"), (-20, "-20"), (0, "0"), (20, "20")):
        y = y_of(vv)
        lines.append(rf"  \draw (0,{y:.3f}) -- (-0.06,{y:.3f}) node[left] {{${lab}$}};")
    # Equilibrium branches
    if low_a:
        lines.append(rf"  \draw[thick] plot coordinates {{{coords((x_of(z), y_of(v)) for z, v in low_a)}}};")
    if mid_s:
        lines.append(rf"  \draw[thick,dashed] plot coordinates {{{coords((x_of(z), y_of(v)) for z, v in mid_s)}}};")
    if up_un:
        lines.append(rf"  \draw[thick,dotted] plot coordinates {{{coords((x_of(z), y_of(v)) for z, v in up_un)}}};")
    if up_st:
        lines.append(rf"  \draw[thick] plot coordinates {{{coords((x_of(z), y_of(v)) for z, v in up_st)}}};")
    # Projected burst trajectory (light gray-black thin solid line)
    orb_pts = [(x_of(z_sub[i]), y_of(v_sub[i])) for i in range(len(z_sub)) if 0.15 <= z_sub[i] <= 0.95]
    lines.append(rf"  \draw[black!65,thin] plot coordinates {{{coords(orb_pts)}}};")
    # Landmarks: open square/circle for fold and Hopf
    xl, yl = x_of(z_fold_l), y_of(v_fold_l)
    xh, yh = x_of(z_hopf), y_of(v_hopf)
    lines.append(rf"  \draw[fill=white,thick] ({xl:.3f},{yl:.3f}) circle (1.6pt) node[below left] {{SN}};")
    lines.append(rf"  \draw[fill=white,thick] ({xh:.3f},{yh:.3f}) circle (1.6pt) node[above right] {{H}};")
    lines.append(r"\end{tikzpicture}")
    sys.stdout.write("\n".join(lines) + "\n")


def emit_regimes():
    specs = [
        (1.0, 200.0, 320.0, r"$k_{\mathrm{Ca}}=1.0$"),
        (1.225, 250.0, 370.0, r"$k_{\mathrm{Ca}}=1.225$"),
        (1.228, 250.0, 370.0, r"$k_{\mathrm{Ca}}=1.228$"),
        (1.3, 250.0, 370.0, r"$k_{\mathrm{Ca}}=1.3$"),
    ]
    lines = [
        r"\begin{tikzpicture}[line cap=round,font=\small]",
        r"  \useasboundingbox (-0.95,-0.55) rectangle (6.75,7.35);",
    ]
    for idx, (k_ca, t0, t1, label) in enumerate(specs):
        yshift = (3 - idx) * 1.80
        t, V, n, ca = integrate_regime(k_ca, t_end=t1, t_burn=t0, max_step=0.05, t_eval_dt=0.05)
        t, V, _, _ = adaptive_thin(t, V, n, ca, dv_min=1.8, dt_max=0.9)
        span = t1 - t0
        pts = [((t[i] - t0) / span * 5.6, (V[i] + 40.0) / 62.0 * 1.25) for i in range(len(t))]
        lines.append(rf"\begin{{scope}}[yshift={yshift:.2f}cm]")
        lines.append(r"  \draw[->] (0,0) -- (5.85,0);")
        lines.append(r"  \draw[->] (0,0) -- (0,1.40);")
        for vv, vl in ((-40, "-40"), (0, "0")):
            yy = (vv + 40.0) / 62.0 * 1.25
            lines.append(rf"  \draw (0,{yy:.3f}) -- (-0.05,{yy:.3f}) node[left] {{${vl}$}};")
        if idx == 3:
            for ms in (0, 60, 120):
                xx = ms / span * 5.6
                lines.append(rf"  \draw ({xx:.3f},0) -- ({xx:.3f},-0.05) node[below] {{${ms}$}};")
            lines.append(r"  \node[right] at (5.85,0) {$t$};")
        lines.append(rf"  \node[above right] at (0.08,1.22) {{{label}}};")
        lines.append(rf"  \draw[thick] plot coordinates {{{coords(pts)}}};")
        lines.append(r"\end{scope}")
    lines.append(r"\end{tikzpicture}")
    sys.stdout.write("\n".join(lines) + "\n")


def emit_retmap():
    t, V, n, ca = integrate_regime(1.228, t_end=1000.0, t_burn=200.0, max_step=0.04)
    cr = down_crossings(t, V, n, ca)
    cas = np.array([c[2] for c in cr])
    c_lo, c_hi = 1.46, 1.75
    span = c_hi - c_lo

    def xy(c):
        return (c - c_lo) / span * 4.2

    pairs = sorted(zip(cas[:-1], cas[1:]))
    # Sample evenly so TikZ stays compact while showing the full unimodal fold
    # Estimate fixed point crossing from sorted pairs
    fp = None
    for i in range(len(pairs) - 1):
        d1 = pairs[i][1] - pairs[i][0]
        d2 = pairs[i + 1][1] - pairs[i + 1][0]
        if d1 * d2 <= 0 and abs(pairs[i + 1][0] - pairs[i][0]) < 0.05:
            fp = 0.5 * (pairs[i][0] + pairs[i + 1][0])
            break

    lines = [
        r"\begin{tikzpicture}[line cap=round,font=\small]",
        r"  \useasboundingbox (-0.95,-0.65) rectangle (4.95,4.65);",
        r"  \draw[->] (0,0) -- (4.35,0) node[right] {$c_{k}$};",
        r"  \draw[->] (0,0) -- (0,4.35) node[above] {$c_{k+1}$};",
    ]
    for cv in (1.50, 1.60, 1.70):
        pos = xy(cv)
        lines.append(rf"  \draw ({pos:.3f},0) -- ({pos:.3f},-0.06) node[below] {{${cv:.2f}$}};")
        lines.append(rf"  \draw (0,{pos:.3f}) -- (-0.06,{pos:.3f}) node[left] {{${cv:.2f}$}};")
    lines.append(r"  \draw[dashed] (0,0) -- (4.20,4.20);")
    for x, y in pairs:
        if c_lo <= x <= c_hi and c_lo <= y <= c_hi:
            lines.append(rf"  \fill ({xy(x):.3f},{xy(y):.3f}) circle (1.0pt);")
    if fp is not None:
        pf = xy(fp)
        lines.append(rf"  \draw[fill=white,thick] ({pf:.3f},{pf:.3f}) circle (2.0pt);")
    lines.append(r"\end{tikzpicture}")
    sys.stdout.write("\n".join(lines) + "\n")


def emit_lyap():
    curves = [
        (1.228, "thick", r"$1.228$"),
        (1.225, "thick,dashed", r"$1.225$"),
        (1.3, "thin,dotted", r"$1.3$"),
        (1.0, "thin,black!65", r"$1.0$"),
    ]
    t_run = 400.0
    data = []
    ymax = 1.0
    for k_ca, style, lab in curves:
        rate, ts, hist = largest_lyap(k_ca, t_burn=200.0, t_run=t_run, dt_renorm=4.0)
        ymax = max(ymax, float(hist.max()))
        data.append((k_ca, style, lab, rate, ts, hist))
    ym = math.ceil(ymax / 10.0) * 10.0

    def x_of(tv):
        return tv / t_run * 5.6

    def y_of(lv):
        return (lv + 2.0) / (ym + 2.0) * 3.4

    lines = [
        r"\begin{tikzpicture}[line cap=round,font=\small]",
        r"  \useasboundingbox (-0.85,-0.60) rectangle (6.95,3.95);",
        r"  \draw[->] (0,0) -- (5.85,0);",
        r"  \node[below] at (5.85,-0.34) {$t$};",
        r"  \draw[->] (0,0) -- (0,3.55) node[above right] {$\sum\ln(\|\delta_{j}\|/\delta_{0})$};",
    ]
    for tv in (0, 200, 400):
        x = x_of(tv)
        lines.append(rf"  \draw ({x:.3f},0) -- ({x:.3f},-0.06) node[below] {{${tv}$}};")
    for lv in (0, int(ym // 2), int(ym)):
        y = y_of(lv)
        lines.append(rf"  \draw (0,{y:.3f}) -- (-0.06,{y:.3f}) node[left] {{${lv}$}};")
    label_dy = {1.228: 0.0, 1.225: 0.0, 1.3: 0.16, 1.0: -0.14}
    for k_ca, style, lab, _, ts, hist in data:
        pts = [(x_of(ts[i]), y_of(hist[i])) for i in range(0, len(ts), 2)]
        lines.append(rf"  \draw[{style}] plot coordinates {{{coords(pts)}}};")
        lx, ly = pts[-1]
        lines.append(rf"  \node[right] at ({lx + 0.08:.3f},{ly + label_dy.get(k_ca, 0.0):.3f}) {{{lab}}};")
    lines.append(r"\end{tikzpicture}")
    sys.stdout.write("\n".join(lines) + "\n")


def emit_theta():
    tfs = np.linspace(0.3, 4.2, 160)
    rhos = [theta_avg_spikes(tf, alpha=0.6, I=1.0) for tf in tfs]
    rmax = 1.6

    def x_of(tf):
        return (tf - 0.3) / 3.9 * 5.6

    def y_of(r):
        return r / rmax * 3.1

    pts = [(x_of(tf), y_of(r)) for tf, r in zip(tfs, rhos)]
    lines = [
        r"\begin{tikzpicture}[line cap=round,font=\small]",
        r"  \useasboundingbox (-0.85,-0.60) rectangle (6.25,3.55);",
        r"  \draw[->] (0,0) -- (5.80,0) node[right] {$T_{f}$};",
        r"  \draw[->] (0,0) -- (0,3.30) node[above] {$\rho$};",
    ]
    for tf in (1, 2, 3, 4):
        x = x_of(tf)
        lines.append(rf"  \draw ({x:.3f},0) -- ({x:.3f},-0.06) node[below] {{${tf}$}};")
    for rv, lab in ((0.0, "0"), (0.5, "1/2"), (1.0, "1"), (1.5, "3/2")):
        y = y_of(rv)
        lines.append(rf"  \draw (0,{y:.3f}) -- (-0.06,{y:.3f}) node[left] {{${lab}$}};")
    lines.append(rf"  \draw[thick] plot coordinates {{{coords(pts)}}};")
    lines.append(r"\end{tikzpicture}")
    sys.stdout.write("\n".join(lines) + "\n")


def run_check():
    folds, hopfs = landmarks()
    assert len(folds) == 2 and len(hopfs) == 1
    assert abs(folds[0][1] - 0.3672) < 0.005
    assert abs(hopfs[0][1] - 0.4810) < 0.005
    assert abs(folds[1][1] - 2.7626) < 0.01
    print(f"folds: left=({folds[0][0]:.3f}, z={folds[0][1]:.4f}), right=({folds[1][0]:.3f}, z={folds[1][1]:.4f})", file=sys.stderr)
    print(f"hopf: ({hopfs[0][0]:.3f}, z={hopfs[0][1]:.4f}, det={hopfs[0][2]:.2f})", file=sys.stderr)

    t, V, n, ca = integrate_regime(1.0)
    bc = burst_counts(down_crossings(t, V, n, ca))
    assert len(bc) >= 5 and set(bc) == {4}, f"k=1.0 bursts={bc}"
    print(f"k_Ca=1.000: periodic 4-spike bursting, z=[{ca.min()/(1+ca.min()):.3f},{ca.max()/(1+ca.max()):.3f}]", file=sys.stderr)

    t, V, n, ca = integrate_regime(1.225, t_end=800.0)
    bc = burst_counts(down_crossings(t, V, n, ca))
    assert len(bc) >= 3 and len(set(bc)) > 1, f"k=1.225 bursts={bc}"
    print(f"k_Ca=1.225: chaotic bursting, bursts={bc[:8]}", file=sys.stderr)

    t, V, n, ca = integrate_regime(1.228, t_end=1000.0)
    cr = down_crossings(t, V, n, ca)
    ns = [c[1] for c in cr]
    cas = [c[2] for c in cr]
    assert len(cr) > 50 and 0.34 < min(ns) and max(ns) < 0.36
    print(f"k_Ca=1.228: chaotic spiking, crossings={len(cr)}, n=[{min(ns):.4f},{max(ns):.4f}], Ca=[{min(cas):.3f},{max(cas):.3f}]", file=sys.stderr)

    t, V, n, ca = integrate_regime(1.3, t_end=600.0)
    cr = down_crossings(t, V, n, ca)
    cas = [c[2] for c in cr]
    assert len(burst_counts(cr)) == 1 and (max(cas) - min(cas)) < 0.01
    print(f"k_Ca=1.300: periodic tonic spiking, Ca=[{min(cas):.3f},{max(cas):.3f}]", file=sys.stderr)

    rates = {}
    for k in (1.0, 1.225, 1.228, 1.3):
        r, _, _ = largest_lyap(k, t_burn=200.0, t_run=400.0, dt_renorm=4.0)
        rates[k] = r
        print(f"lyap(k_Ca={k:.3f}) ~ {r:+.5f}", file=sys.stderr)
    assert abs(rates[1.0]) < 0.01 and abs(rates[1.3]) < 0.01
    assert rates[1.225] > 0.02 and rates[1.228] > 0.02

    # Theta neuron locking check: alpha = 0.6 produces flat 1:1 plateau
    r_zero = theta_avg_spikes(math.pi, alpha=0.0, I=1.0)
    assert abs(r_zero - 1.0) < 1e-6
    r_lock = [theta_avg_spikes(tf, alpha=0.6, I=1.0) for tf in (2.6, 2.8, 3.0)]
    print(f"theta alpha=0.6 plateau check: {[round(x, 4) for x in r_lock]}", file=sys.stderr)
    assert max(abs(x - 1.0) for x in r_lock) < 1e-4

    print("CHECK OK", file=sys.stderr)


def viridis_hex(u):
    """Compact linear-interpolated viridis palette over [0.15, 0.90] (legible on light & dark)."""
    stops = [
        (0.00, (0x46, 0x34, 0x80)),  # 0.15
        (0.25, (0x31, 0x68, 0x8E)),  # ~0.34
        (0.50, (0x21, 0x91, 0x8C)),  # ~0.52
        (0.75, (0x5E, 0xC9, 0x62)),  # ~0.71
        (1.00, (0xBD, 0xDF, 0x26)),  # 0.90
    ]
    u = max(0.0, min(1.0, float(u)))
    for i in range(len(stops) - 1):
        u0, c0 = stops[i]
        u1, c1 = stops[i + 1]
        if u <= u1:
            t = (u - u0) / (u1 - u0)
            r = int(round(c0[0] + t * (c1[0] - c0[0])))
            g = int(round(c0[1] + t * (c1[1] - c0[1])))
            b = int(round(c0[2] + t * (c1[2] - c0[2])))
            return f"#{r:02x}{g:02x}{b:02x}"
    return "#bddf26"


def write_svg_sync(path):
    """Synchronized SMIL-animated SVG: left (z, V) slow-fast burst, right V(t)."""
    folds, hopfs = landmarks()
    v_fl, z_fl = folds[0]
    v_fr, z_fr = folds[1]
    v_h, z_h, _ = hopfs[0]

    # One exact periodic burst cycle (k_Ca = 1.0), adaptively thinned for smooth spikes
    t, V, n, ca = integrate_regime(1.0, t_end=450.0, t_burn=250.0, max_step=0.05, t_eval_dt=0.04)
    z_all = ca / (ca + 1.0)
    i0 = int(np.argmin(z_all[:1000]))
    i1 = i0 + 800 + int(np.argmin(z_all[i0 + 800:i0 + 1600]))
    ts, Vs, _, cas = adaptive_thin(t[i0:i1 + 1] - t[i0], V[i0:i1 + 1], n[i0:i1 + 1], ca[i0:i1 + 1], dv_min=1.0, dt_max=0.6)
    zs = cas / (cas + 1.0)
    T = float(ts[-1])
    z_min, z_max = float(zs.min()), float(zs.max())

    # Coordinates: viewBox 0 0 680 280
    def zx(z): return 52.0 + (z - 0.25) / 0.50 * 245.0
    def zy(v): return 230.0 - (v + 42.0) / 66.0 * 185.0
    def tx(tv): return 372.0 + (tv / T) * 280.0
    def ty(v): return zy(v)

    def path_of(pts):
        return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    # Fast-subsystem equilibrium branches
    vs_eq = np.linspace(-42.0, 22.0, 400)
    z_eqs = np.array([z_eq(v) for v in vs_eq])
    def branch(mask):
        raw = [(zx(z_eqs[i]), zy(vs_eq[i])) for i in range(len(vs_eq)) if mask[i] and 0.25 <= z_eqs[i] <= 0.75]
        pts = raw[::max(1, len(raw) // 70)]
        if raw and pts[-1] != raw[-1]:
            pts.append(raw[-1])
        return pts

    b_low = branch(vs_eq <= v_fl)
    b_mid = branch((vs_eq >= v_fl) & (vs_eq <= v_fr))
    b_un = branch((vs_eq >= v_fr) & (vs_eq <= v_h))
    b_st = branch(vs_eq >= v_h)

    # Color-graded orbit segments (z normalized to [0, 1])
    segs = []
    for i in range(len(ts) - 1):
        j = i + 1
        col = viridis_hex((zs[i] - z_min) / max(1e-9, z_max - z_min))
        segs.append(f'<line x1="{zx(zs[i]):.1f}" y1="{zy(Vs[i]):.1f}" x2="{zx(zs[j]):.1f}" y2="{zy(Vs[j]):.1f}" stroke="{col}" stroke-width="1.9" stroke-linecap="round"/>')
        segs.append(f'<line x1="{tx(ts[i]):.1f}" y1="{ty(Vs[i]):.1f}" x2="{tx(ts[j]):.1f}" y2="{ty(Vs[j]):.1f}" stroke="{col}" stroke-width="1.9" stroke-linecap="round"/>')

    # Synchronized motion keyframes (keyTimes in [0,1] matching real model time!)
    step_k = max(1, len(ts) // 110)
    idxs = list(range(0, len(ts), step_k))
    if idxs[-1] != len(ts) - 1:
        idxs.append(len(ts) - 1)
    kt = ";".join(f"{ts[i] / T:.4f}" for i in idxs)
    z_cx = ";".join(f"{zx(zs[i]):.1f}" for i in idxs)
    z_cy = ";".join(f"{zy(Vs[i]):.1f}" for i in idxs)
    t_cx = ";".join(f"{tx(ts[i]):.1f}" for i in idxs)
    t_cy = ";".join(f"{ty(Vs[i]):.1f}" for i in idxs)
    dot_col = ";".join(viridis_hex((zs[i] - z_min) / max(1e-9, z_max - z_min)) for i in idxs)

    axis_c = "#7b848e"
    dur = "8s"
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 280" width="680" height="280" role="img" aria-label="Synchronized square-wave Morris-Lecar burst on the fast-subsystem curve and voltage trace">',
        f'<g font-family="ui-sans-serif,system-ui,sans-serif" font-size="11" fill="{axis_c}">',
        # Left panel axes
        f'<line x1="52" y1="230" x2="305" y2="230" stroke="{axis_c}" stroke-width="1"/>',
        f'<line x1="52" y1="230" x2="52" y2="38" stroke="{axis_c}" stroke-width="1"/>',
        '<text x="310" y="234">z</text><text x="48" y="31" text-anchor="middle">V</text>',
        '<text x="176" y="20" text-anchor="middle" font-weight="600">Fast-subsystem projection (k_Ca = 1.0, g_KCa = 0.25)</text>',
        # Right panel axes
        f'<line x1="372" y1="230" x2="658" y2="230" stroke="{axis_c}" stroke-width="1"/>',
        f'<line x1="372" y1="230" x2="372" y2="38" stroke="{axis_c}" stroke-width="1"/>',
        '<text x="663" y="234">t</text><text x="368" y="31" text-anchor="middle">V</text>',
        f'<text x="515" y="20" text-anchor="middle" font-weight="600">Voltage trace (one period, {T:.1f} ms)</text>',
    ]
    for zv in (0.3, 0.5, 0.7):
        x = zx(zv)
        parts.append(f'<line x1="{x:.1f}" y1="230" x2="{x:.1f}" y2="235" stroke="{axis_c}"/><text x="{x:.1f}" y="248" text-anchor="middle">{zv:.1f}</text>')
    for vv in (-40, -20, 0, 20):
        y = zy(vv)
        parts.append(f'<line x1="47" y1="{y:.1f}" x2="52" y2="{y:.1f}" stroke="{axis_c}"/><text x="43" y="{y+4:.1f}" text-anchor="end">{vv}</text>')
        parts.append(f'<line x1="367" y1="{y:.1f}" x2="372" y2="{y:.1f}" stroke="{axis_c}"/><text x="363" y="{y+4:.1f}" text-anchor="end">{vv}</text>')
    for tv in (0, 20, 40):
        if tv <= T + 1:
            x = tx(tv)
            parts.append(f'<line x1="{x:.1f}" y1="230" x2="{x:.1f}" y2="235" stroke="{axis_c}"/><text x="{x:.1f}" y="248" text-anchor="middle">{tv}</text>')
    # Equilibrium curve (connected cleanly at SN and H)
    if b_low: parts.append(f'<path d="{path_of(b_low)}" fill="none" stroke="{axis_c}" stroke-width="1.6"/>')
    if b_mid: parts.append(f'<path d="{path_of(b_mid)}" fill="none" stroke="{axis_c}" stroke-width="1.5" stroke-dasharray="5,4"/>')
    if b_un:
        b_un = b_un + [(zx(z_h), zy(v_h))]
        parts.append(f'<path d="{path_of(b_un)}" fill="none" stroke="{axis_c}" stroke-width="1.5" stroke-dasharray="2,3"/>')
    if b_st:
        b_st = [(zx(z_h), zy(v_h))] + b_st
        parts.append(f'<path d="{path_of(b_st)}" fill="none" stroke="{axis_c}" stroke-width="1.6"/>')
    # Fold & Hopf markers
    parts.append(f'<circle cx="{zx(z_fl):.1f}" cy="{zy(v_fl):.1f}" r="3.5" fill="none" stroke="{axis_c}" stroke-width="1.5"/>')
    parts.append(f'<text x="{zx(z_fl)-6:.1f}" y="{zy(v_fl)+14:.1f}" text-anchor="end">SN</text>')
    if 0.25 <= z_h <= 0.75:
        parts.append(f'<circle cx="{zx(z_h):.1f}" cy="{zy(v_h):.1f}" r="3.5" fill="none" stroke="{axis_c}" stroke-width="1.5"/>')
        parts.append(f'<text x="{zx(z_h)+7:.1f}" y="{zy(v_h)-6:.1f}">H</text>')
    # Color-graded orbit
    parts.extend(segs)
    # Moving vertical guide on right panel + synced beads
    parts.append(f'<line x1="{tx(0):.1f}" y1="45" x2="{tx(0):.1f}" y2="230" stroke="{axis_c}" stroke-width="0.8" stroke-dasharray="3,3" opacity="0.65">'
                 f'<animate attributeName="x1" values="{t_cx}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
                 f'<animate attributeName="x2" values="{t_cx}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></line>')
    parts.append(f'<circle cx="{zx(zs[0]):.1f}" cy="{zy(Vs[0]):.1f}" r="5" stroke="#57606a" stroke-width="1.2">'
                 f'<animate attributeName="cx" values="{z_cx}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
                 f'<animate attributeName="cy" values="{z_cy}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
                 f'<animate attributeName="fill" values="{dot_col}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></circle>')
    parts.append(f'<circle cx="{tx(0):.1f}" cy="{ty(Vs[0]):.1f}" r="5" stroke="#57606a" stroke-width="1.2">'
                 f'<animate attributeName="cx" values="{t_cx}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
                 f'<animate attributeName="cy" values="{t_cy}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
                 f'<animate attributeName="fill" values="{dot_col}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></circle>')
    parts.append('<text x="340" y="270" text-anchor="middle" font-size="10">Color encodes slow gate z from low (purple) to high (yellow-green); motion advances at uniform model time.</text>')
    parts.append('</g></svg>\n')
    with open(path, "w") as f:
        f.write("\n".join(parts))
    print(f"wrote {path} ({sum(len(p)+1 for p in parts)} bytes)", file=sys.stderr)


def write_svg_3d(path):
    """Rotating 3D orthographic SVG of the (z, n, V) square-wave bursting orbit."""
    t, V, n, ca = integrate_regime(1.0, t_end=450.0, t_burn=250.0, max_step=0.05, t_eval_dt=0.04)
    z_all = ca / (ca + 1.0)
    i0 = int(np.argmin(z_all[:1000]))
    i1 = i0 + 800 + int(np.argmin(z_all[i0 + 800:i0 + 1600]))
    _, Vs, ns, cas = adaptive_thin(t[i0:i1 + 1], V[i0:i1 + 1], n[i0:i1 + 1], ca[i0:i1 + 1], dv_min=1.6, dt_max=0.9)
    zs = cas / (cas + 1.0)
    # Normalize to [-1, 1]^3
    def norm(a): return 2.0 * (a - a.min()) / max(1e-9, a.max() - a.min()) - 1.0
    xn, yn, zn = norm(zs), norm(ns), norm(Vs)
    z_min, z_max = float(zs.min()), float(zs.max())

    # 36 evenly spaced yaw frames for a smooth 360-degree loop
    n_frames = 36
    elev = math.radians(22.0)
    ce, se = math.cos(elev), math.sin(elev)
    def proj(x, y, z, yaw):
        cy, sy = math.cos(yaw), math.sin(yaw)
        xr = cy * x + sy * y
        yr = -sy * x + cy * y
        yp = ce * z + se * yr
        return 210.0 + xr * 90.0, 158.0 - yp * 68.0

    # Build animated axis segments + 8 color-binned orbit chunks
    n_bins = 8
    edges = np.linspace(0, len(zs) - 1, n_bins + 1, dtype=int)
    kt = ";".join(f"{k / n_frames:.4f}" for k in range(n_frames + 1))
    yaws = [2.0 * math.pi * (k / n_frames) for k in range(n_frames + 1)]
    axis_c = "#7b848e"
    dur = "14s"
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 300" width="420" height="300" role="img" aria-label="Rotating 3D bursting orbit in (z, n, V) space">',
        f'<g font-family="ui-sans-serif,system-ui,sans-serif" font-size="11" fill="{axis_c}">',
        '<text x="210" y="20" text-anchor="middle" font-weight="600">3D square-wave bursting orbit (z, n, V)</text>',
    ]
    # Axes from (-1,-1,-1)
    for (ax, ay, az), label in (((1.15, -1, -1), "z"), ((-1, 1.15, -1), "n"), ((-1, -1, 1.15), "V")):
        x1s, y1s, x2s, y2s = [], [], [], []
        for yaw in yaws:
            p1 = proj(-1, -1, -1, yaw)
            p2 = proj(ax, ay, az, yaw)
            x1s.append(f"{p1[0]:.1f}"); y1s.append(f"{p1[1]:.1f}")
            x2s.append(f"{p2[0]:.1f}"); y2s.append(f"{p2[1]:.1f}")
        parts.append(f'<line x1="{x1s[0]}" y1="{y1s[0]}" x2="{x2s[0]}" y2="{y2s[0]}" stroke="{axis_c}" stroke-width="1" stroke-dasharray="3,2">'
                     f'<animate attributeName="x1" values="{";".join(x1s)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
                     f'<animate attributeName="y1" values="{";".join(y1s)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
                     f'<animate attributeName="x2" values="{";".join(x2s)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
                     f'<animate attributeName="y2" values="{";".join(y2s)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></line>')
        lx = ";".join(f"{proj(ax*1.08 if ax>0 else ax, ay*1.08 if ay>0 else ay, az*1.08 if az>0 else az, yaw)[0]:.1f}" for yaw in yaws)
        ly = ";".join(f"{proj(ax*1.08 if ax>0 else ax, ay*1.08 if ay>0 else ay, az*1.08 if az>0 else az, yaw)[1]:.1f}" for yaw in yaws)
        parts.append(f'<text x="{lx.split(";")[0]}" y="{ly.split(";")[0]}" font-weight="600">{label}'
                     f'<animate attributeName="x" values="{lx}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
                     f'<animate attributeName="y" values="{ly}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></text>')
    # Orbit bins
    for b in range(n_bins):
        a, c = int(edges[b]), int(edges[b + 1])
        col = viridis_hex((float(zs[(a + c) // 2]) - z_min) / max(1e-9, z_max - z_min))
        ds = []
        for yaw in yaws:
            pts = [proj(xn[i], yn[i], zn[i], yaw) for i in range(a, c + 1)]
            ds.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts))
        parts.append(f'<path d="{ds[0]}" fill="none" stroke="{col}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
                     f'<animate attributeName="d" values="{";".join(ds)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></path>')
    parts.append('<text x="210" y="286" text-anchor="middle" font-size="10">Table 5.1 square-wave column with g_KCa = 0.25, k_Ca = 1.0 (full 360° turntable).</text>')
    parts.append('</g></svg>\n')
    with open(path, "w") as f:
        f.write("\n".join(parts))
    print(f"wrote {path} ({sum(len(p)+1 for p in parts)} bytes)", file=sys.stderr)


def write_svg_cobweb(path):
    """Animated SVG showing consecutive iterates on the k_Ca = 1.228 Poincare return map."""
    t, V, n, ca = integrate_regime(1.228, t_end=1000.0, t_burn=200.0, max_step=0.04)
    cr = down_crossings(t, V, n, ca)
    cas = np.array([c[2] for c in cr])
    c_lo, c_hi = 1.46, 1.75
    def xy_x(c): return 56.0 + (c - c_lo) / (c_hi - c_lo) * 240.0
    def xy_y(c): return 284.0 - (c - c_lo) / (c_hi - c_lo) * 240.0
    pairs = [(float(cas[i]), float(cas[i + 1])) for i in range(min(40, len(cas) - 1))
             if c_lo <= cas[i] <= c_hi and c_lo <= cas[i + 1] <= c_hi]
    sp = sorted(zip(cas[:-1], cas[1:]))
    fp = None
    for i in range(len(sp) - 1):
        if (sp[i][1] - sp[i][0]) * (sp[i + 1][1] - sp[i + 1][0]) <= 0 and abs(sp[i + 1][0] - sp[i][0]) < 0.05:
            fp = 0.5 * (sp[i][0] + sp[i + 1][0])
            break
    axis_c = "#7b848e"
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 330" width="340" height="330" role="img" aria-label="Animated consecutive iterates on the chaotic spiking Poincare return map">',
        f'<g font-family="ui-sans-serif,system-ui,sans-serif" font-size="11" fill="{axis_c}">',
        '<text x="176" y="18" text-anchor="middle" font-weight="600">Chaotic spiking return map (k<tspan dy="3" font-size="8">Ca</tspan><tspan dy="-3"> = 1.228)</tspan></text>',
        f'<line x1="56" y1="284" x2="304" y2="284" stroke="{axis_c}" stroke-width="1"/>',
        f'<line x1="56" y1="284" x2="56" y2="40" stroke="{axis_c}" stroke-width="1"/>',
        '<text x="309" y="288">c<tspan dy="3" font-size="8">k</tspan></text><text x="54" y="34" text-anchor="middle">c<tspan dy="3" font-size="8">k+1</tspan></text>',
        f'<line x1="{xy_x(c_lo):.1f}" y1="{xy_y(c_lo):.1f}" x2="{xy_x(c_hi):.1f}" y2="{xy_y(c_hi):.1f}" stroke="{axis_c}" stroke-dasharray="5,4"/>',
    ]
    for cv in (1.50, 1.60, 1.70):
        parts.append(f'<text x="{xy_x(cv):.1f}" y="300" text-anchor="middle">{cv:.2f}</text>')
        parts.append(f'<text x="48" y="{xy_y(cv)+4:.1f}" text-anchor="end">{cv:.2f}</text>')
    # All sampled attractor points
    for x, y in sp:
        if c_lo <= x <= c_hi and c_lo <= y <= c_hi:
            parts.append(f'<circle cx="{xy_x(x):.1f}" cy="{xy_y(y):.1f}" r="2.2" fill="#31688e" opacity="0.65"/>')
    if fp is not None:
        parts.append(f'<circle cx="{xy_x(fp):.1f}" cy="{xy_y(fp):.1f}" r="4.5" fill="none" stroke="{axis_c}" stroke-width="1.6"/>')
    # Animated jumping cobweb step line + dot over consecutive pairs
    n_p = len(pairs)
    dur = f"{max(6, n_p // 2)}s"
    kt = ";".join(f"{i / max(1, n_p - 1):.4f}" for i in range(n_p))
    cxs = ";".join(f"{xy_x(x):.1f}" for x, _ in pairs)
    cys = ";".join(f"{xy_y(y):.1f}" for _, y in pairs)
    diag_x = ";".join(f"{xy_x(x):.1f}" for x, _ in pairs)
    diag_y = ";".join(f"{xy_y(x):.1f}" for x, _ in pairs)
    parts.append(f'<line x1="{xy_x(pairs[0][0]):.1f}" y1="{xy_y(pairs[0][0]):.1f}" x2="{xy_x(pairs[0][0]):.1f}" y2="{xy_y(pairs[0][1]):.1f}" stroke="#21918c" stroke-width="2.0">'
                 f'<animate attributeName="x1" values="{diag_x}" keyTimes="{kt}" calcMode="discrete" dur="{dur}" repeatCount="indefinite"/>'
                 f'<animate attributeName="y1" values="{diag_y}" keyTimes="{kt}" calcMode="discrete" dur="{dur}" repeatCount="indefinite"/>'
                 f'<animate attributeName="x2" values="{cxs}" keyTimes="{kt}" calcMode="discrete" dur="{dur}" repeatCount="indefinite"/>'
                 f'<animate attributeName="y2" values="{cys}" keyTimes="{kt}" calcMode="discrete" dur="{dur}" repeatCount="indefinite"/></line>')
    parts.append(f'<circle cx="{xy_x(pairs[0][0]):.1f}" cy="{xy_y(pairs[0][1]):.1f}" r="5" fill="#21918c" stroke="#1f2328" stroke-width="1.2">'
                 f'<animate attributeName="cx" values="{cxs}" keyTimes="{kt}" calcMode="discrete" dur="{dur}" repeatCount="indefinite"/>'
                 f'<animate attributeName="cy" values="{cys}" keyTimes="{kt}" calcMode="discrete" dur="{dur}" repeatCount="indefinite"/></circle>')
    parts.append('<text x="170" y="320" text-anchor="middle" font-size="10">Consecutive V = 0 down-crossings (open circle = unstable fixed point).</text>')
    parts.append('</g></svg>\n')
    with open(path, "w") as f:
        f.write("\n".join(parts))
    print(f"wrote {path} ({sum(len(p)+1 for p in parts)} bytes)", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fig", choices=["zcurve", "regimes", "retmap", "lyap", "theta"])
    ap.add_argument("--svg-sync")
    ap.add_argument("--svg-3d")
    ap.add_argument("--svg-cobweb")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        run_check()
    if args.svg_sync:
        write_svg_sync(args.svg_sync)
    if args.svg_3d:
        write_svg_3d(args.svg_3d)
    if args.svg_cobweb:
        write_svg_cobweb(args.svg_cobweb)
    if args.fig == "zcurve":
        emit_zcurve()
    elif args.fig == "regimes":
        emit_regimes()
    elif args.fig == "retmap":
        emit_retmap()
    elif args.fig == "lyap":
        emit_lyap()
    elif args.fig == "theta":
        emit_theta()
    elif not (args.check or args.svg_sync or args.svg_3d or args.svg_cobweb):
        ap.error("specify --fig, --svg-*, or --check")


if __name__ == "__main__":
    main()
