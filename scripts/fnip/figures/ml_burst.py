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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fig", choices=["zcurve", "regimes", "retmap", "lyap", "theta"])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        run_check()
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
    elif not args.check:
        ap.error("specify --fig or --check")


if __name__ == "__main__":
    main()
