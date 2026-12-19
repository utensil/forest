#!/usr/bin/env python3
"""Computed Ch. 5 bifurcation figures and step-vs-ramp animation for Morris-Lecar
(Ermentrout-Terman (3.1), Table 3.1 Hopf and SNLC columns).

Modes:
  --fig hopf_bif    One-parameter Hopf-column bifurcation diagram (fnip-0101)
  --fig codim2      Two-parameter Bautin (Hopf col) & BT (SNLC col) curves (fnip-0109)
  --fig stepramp    Step vs. slow-ramp voltage traces at I_app = 60 -> 85 (fnip-0111)
  --svg-stepramp P  Animated SVG comparing step and ramp in real model time (fnip-0111)
  --check           Run numerical checks on all landmarks and protocols
"""

import argparse
import math
import sys

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

# Shared Morris-Lecar constants (Table 3.1, p. 51)
ECA, EK, EL = 120.0, -84.0, -60.0
GK, GL, V1, V2, C = 8.0, 2.0, -1.2, 18.0, 20.0
HOPF_COL = dict(gCa=4.4, V3=2.0, V4=30.0, phi=0.04)
SNLC_COL = dict(gCa=4.0, V3=12.0, V4=17.4, phi=0.067)


def minf(v): return 0.5 * (1.0 + np.tanh((v - V1) / V2))
def dminf(v): return 0.5 / (V2 * np.cosh((v - V1) / V2) ** 2)
def ninf(v, col): return 0.5 * (1.0 + np.tanh((v - col["V3"]) / col["V4"]))
def dninf(v, col): return 0.5 / (col["V4"] * np.cosh((v - col["V3"]) / col["V4"]) ** 2)
def tau_n(v, col): return 1.0 / np.cosh((v - col["V3"]) / (2.0 * col["V4"]))


def I_of_V(v, col):
    return GL * (v - EL) + GK * ninf(v, col) * (v - EK) + col["gCa"] * minf(v) * (v - ECA)


def jacobian(v, col, phi=None):
    if phi is None:
        phi = col["phi"]
    n = ninf(v, col)
    dfV = (-GL - GK * n - col["gCa"] * (dminf(v) * (v - ECA) + minf(v))) / C
    dfn = -GK * (v - EK) / C
    dgV = phi * dninf(v, col) / tau_n(v, col)
    dgn = -phi / tau_n(v, col)
    return dfV, dfn, dgV, dgn


def rhs_ml(t, y, I_fn, col, phi=None):
    if phi is None:
        phi = col["phi"]
    v, n = y
    I = I_fn(t) if callable(I_fn) else I_fn
    dV = (I - GL * (v - EL) - GK * n * (v - EK) - col["gCa"] * minf(v) * (v - ECA)) / C
    dn = phi * (ninf(v, col) - n) / tau_n(v, col)
    return [dV, dn]


def l1_kuznetsov_2d(v, col, phi):
    """Exact first Lyapunov coefficient l1(0) via Kuznetsov (3.20)/(5.39) in 2D using complex finite differences."""
    dfV, dfn, dgV, dgn = jacobian(v, col, phi)
    tr = dfV + dgn
    det = dfV * dgn - dfn * dgV
    if det <= 0 or abs(tr) > 1e-6:
        return float("nan")
    w = math.sqrt(det)
    # Eigenvector q: (A - i w I) q = 0 => (dfV - i w) q1 + dfn q2 = 0
    q = np.array([dfn, -(dfV - 1j * w)], dtype=complex)
    q = q / np.linalg.norm(q)
    # Adjoint eigenvector p: (A^T + i w I) p = 0 => (dfV + i w) p1 + dgV p2 = 0
    p = np.array([dgV, -(dfV + 1j * w)], dtype=complex)
    # Normalize <p, q> = 1 where <p, q> = conj(p).q
    p = p / np.conj(np.vdot(p, q))

    n0 = ninf(v, col)
    def F(dv, dn):
        vv = v + dv
        nn = n0 + dn
        f1 = (I_of_V(v, col) - GL * (vv - EL) - GK * nn * (vv - EK) - col["gCa"] * minf(vv) * (vv - ECA)) / C
        f2 = phi * (ninf(vv, col) - nn) / tau_n(vv, col)
        return np.array([f1, f2])

    h = 1e-4
    # Directional 2nd and 3rd derivatives for B(x,y) and C(x,y,z) via polarization / finite diff
    def D2(a, b):
        return (F(*(h * (a + b))) - F(*(h * (a - b))) - F(*(h * (-a + b))) + F(*(h * (-a - b)))) / (4.0 * h * h)
    # For real-symmetric bilinear B, extend linearly to complex vectors
    e = [np.array([1.0, 0.0]), np.array([0.0, 1.0])]
    B_mat = [[D2(e[i], e[j]) for j in range(2)] for i in range(2)]
    def B(u, z):
        res = np.zeros(2, dtype=complex)
        for i in range(2):
            for j in range(2):
                res += u[i] * z[j] * B_mat[i][j]
        return res
    def D3(a, b, c):
        hc = 5e-3
        def Fv(s1, s2, s3):
            return F(*(hc * (s1 * a + s2 * b + s3 * c)))
        return (Fv(1,1,1) - Fv(1,1,-1) - Fv(1,-1,1) + Fv(1,-1,-1)
                - Fv(-1,1,1) + Fv(-1,1,-1) + Fv(-1,-1,1) - Fv(-1,-1,-1)) / (8.0 * hc ** 3)
    C_mat = [[[D3(e[i], e[j], e[k]) for k in range(2)] for j in range(2)] for i in range(2)]
    def C3(u, z, r):
        res = np.zeros(2, dtype=complex)
        for i in range(2):
            for j in range(2):
                for k in range(2):
                    res += u[i] * z[j] * r[k] * C_mat[i][j][k]
        return res

    g20 = np.vdot(p, B(q, q))
    g11 = np.vdot(p, B(q, np.conj(q)))
    g21 = np.vdot(p, C3(q, q, np.conj(q)))
    return float((1.0 / (2.0 * w * w)) * np.real(1j * g20 * g11 + w * g21))


def hopf_curve_points():
    """Along the Hopf curve (trace = 0, det > 0) parametrized by V."""
    vs = np.linspace(-32.0, 14.0, 200)
    pts = []
    for v in vs:
        dfV, dfn, dgV, dgn = jacobian(v, HOPF_COL, phi=1.0)
        # tr = dfV + phi * dgn = 0 => phi = -dfV / dgn
        if dfV <= 0:
            continue
        phi = -dfV / dgn
        if phi <= 0.01 or phi > 1.2:
            continue
        _, _, dgV_p, dgn_p = jacobian(v, HOPF_COL, phi=phi)
        det = dfV * dgn_p - dfn * dgV_p
        if det <= 0:
            continue
        I = I_of_V(v, HOPF_COL)
        l1 = l1_kuznetsov_2d(v, HOPF_COL, phi)
        pts.append((I, phi, v, l1))
    return pts


def run_check():
    # Bautin check along Hopf curve
    pts = hopf_curve_points()
    sup = [p for p in pts if p[3] < 0]
    bautins = []
    for i in range(len(pts) - 1):
        if pts[i][3] * pts[i + 1][3] < 0:
            f = abs(pts[i][3]) / (abs(pts[i][3]) + abs(pts[i + 1][3]))
            Ib = pts[i][0] + f * (pts[i + 1][0] - pts[i][0])
            pb = pts[i][1] + f * (pts[i + 1][1] - pts[i][1])
            bautins.append((Ib, pb))
    print(f"Bautin points (Hopf col): {[(round(a,2), round(b,3)) for a,b in bautins]}", file=sys.stderr)
    assert len(bautins) == 2
    assert abs(bautins[0][0] - 124.5) < 2.0 and abs(bautins[1][0] - 165.7) < 2.0

    # Hopf points at phi = 0.04
    def tr_004(v):
        a, _, _, d = jacobian(v, HOPF_COL, 0.04)
        return a + d
    vs = np.linspace(-40, 20, 400)
    hs = []
    for i in range(len(vs) - 1):
        if tr_004(vs[i]) * tr_004(vs[i + 1]) < 0:
            vr = brentq(tr_004, vs[i], vs[i + 1])
            hs.append((I_of_V(vr, HOPF_COL), vr))
    print(f"Hopf points at phi=0.04: {[(round(a,2), round(b,2)) for a,b in hs]}", file=sys.stderr)
    assert len(hs) == 2 and abs(hs[0][0] - 93.86) < 0.5 and abs(hs[1][0] - 212.02) < 0.5

    # SNLC folds & BT points
    vs = np.linspace(-50, 15, 600)
    dI = lambda v: (I_of_V(v + 1e-5, SNLC_COL) - I_of_V(v - 1e-5, SNLC_COL)) / 2e-5
    bts = []
    for i in range(len(vs) - 1):
        if dI(vs[i]) * dI(vs[i + 1]) < 0:
            vf = brentq(dI, vs[i], vs[i + 1])
            dfV, _, _, dgn = jacobian(vf, SNLC_COL, phi=1.0)
            phi_bt = -dfV / dgn
            bts.append((I_of_V(vf, SNLC_COL), phi_bt, vf))
    bts.sort(key=lambda r: r[0])  # SN1 at I ~ -9.95, SN2 at I ~ 39.96
    print(f"SNLC BT points (I, phi, V): {[(round(a,2), round(b,4), round(c,2)) for a,b,c in bts]}", file=sys.stderr)
    assert len(bts) == 2

    # Step vs ramp at I_app = 60 -> 85
    sol_rest = solve_ivp(rhs_ml, (0, 500), [-36.0, 0.07], args=(60.0, HOPF_COL), method="DOP853", rtol=1e-9, atol=1e-11)
    y0 = sol_rest.y[:, -1]
    sol_step = solve_ivp(rhs_ml, (0, 200), y0, args=(85.0, HOPF_COL), method="DOP853", rtol=1e-9, atol=1e-11, max_step=0.5)
    sol_ramp = solve_ivp(rhs_ml, (0, 600), y0, args=(lambda t: 60.0 + 25.0 * min(1.0, t / 500.0), HOPF_COL),
                         method="DOP853", rtol=1e-9, atol=1e-11, max_step=1.0)
    print(f"step peak={sol_step.y[0].max():.2f} mV, ramp peak={sol_ramp.y[0].max():.2f} mV", file=sys.stderr)
    assert sol_step.y[0].max() > 15.0 and sol_ramp.y[0].max() < -10.0
    print("CHECK OK", file=sys.stderr)


def emit_codim2():
    # Two side-by-side computed panels: Hopf col Bautin curve, SNLC col BT folds
    pts = hopf_curve_points()
    sub_l, sup_m, sub_r = [], [], []
    # Find index range of supercritical (l1 < 0)
    neg_idx = [i for i, p in enumerate(pts) if p[3] < 0]
    i0, i1 = neg_idx[0], neg_idx[-1]
    for i, p in enumerate(pts):
        if i <= i0: sub_l.append(p)
        if i0 <= i <= i1: sup_m.append(p)
        if i >= i1: sub_r.append(p)
    # Exact Bautin points via root-finding on l1(V) along the Hopf curve
    def l1_at_v(v):
        dfV, _, _, dgn = jacobian(v, HOPF_COL, phi=1.0)
        return l1_kuznetsov_2d(v, HOPF_COL, -dfV / dgn)
    def exact_bautin(va, vb):
        vb_root = brentq(l1_at_v, va, vb)
        dfV, _, _, dgn = jacobian(vb_root, HOPF_COL, phi=1.0)
        return (I_of_V(vb_root, HOPF_COL), -dfV / dgn, vb_root, 0.0)
    b_l = exact_bautin(pts[i0 - 1][2], pts[i0][2])
    b_r = exact_bautin(pts[i1][2], pts[i1 + 1][2])
    sub_l = [p for p in sub_l if p[0] < b_l[0]][::2] + [b_l]
    sup_m = [b_l] + [p for p in sup_m if b_l[0] < p[0] < b_r[0]][::2] + [b_r]
    sub_r = [b_r] + [p for p in sub_r if p[0] > b_r[0]][::2]

    def hx(I): return (I - 85.0) / 140.0 * 3.8
    def hy(phi): return phi / 0.50 * 2.6
    def coords(ps): return " ".join(f"({hx(p[0]):.3f},{hy(p[1]):.3f})" for p in ps if 85.0 <= p[0] <= 225.0 and p[1] <= 0.50)

    # SNLC folds
    vs = np.linspace(-50, 15, 600)
    dI = lambda v: (I_of_V(v + 1e-5, SNLC_COL) - I_of_V(v - 1e-5, SNLC_COL)) / 2e-5
    bts = []
    for i in range(len(vs) - 1):
        if dI(vs[i]) * dI(vs[i + 1]) < 0:
            vf = brentq(dI, vs[i], vs[i + 1])
            dfV, _, _, dgn = jacobian(vf, SNLC_COL, phi=1.0)
            bts.append((I_of_V(vf, SNLC_COL), -dfV / dgn))
    bts.sort(key=lambda r: r[0])  # SN1 at I ~ -9.95, SN2 at I ~ 39.96
    def sx(I): return (I + 20.0) / 72.0 * 3.6
    def sy(phi): return phi / 0.50 * 2.6

    lines = [
        r"\begin{tikzpicture}[line cap=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.85,-0.65) rectangle (9.85,3.25);",
        r"\begin{scope}",
        r"  \draw[->] (0,0) -- (3.95,0) node[right] {$I_{\mathrm{app}}$};",
        r"  \draw[->] (0,0) -- (0,2.75) node[above] {$\phi$};",
    ]
    for Iv in (100, 150, 200):
        lines.append(rf"  \draw ({hx(Iv):.3f},0) -- ({hx(Iv):.3f},-0.05) node[below] {{${Iv}$}};")
    for pv in (0.0, 0.2, 0.4):
        lines.append(rf"  \draw (0,{hy(pv):.3f}) -- (-0.05,{hy(pv):.3f}) node[left] {{${pv:.1f}$}};")
    lines.append(rf"  \draw[thick,dashed] plot coordinates {{{coords(sub_l)}}};")
    lines.append(rf"  \draw[thick] plot coordinates {{{coords(sup_m)}}};")
    lines.append(rf"  \draw[thick,dashed] plot coordinates {{{coords(sub_r)}}};")
    lines.append(rf"  \draw[fill=white,thick] ({hx(b_l[0]):.3f},{hy(b_l[1]):.3f}) circle (1.6pt) node[above left] {{$\mathrm{{GH}}_{{1}}$}};")
    lines.append(rf"  \draw[fill=white,thick] ({hx(b_r[0]):.3f},{hy(b_r[1]):.3f}) circle (1.6pt) node[above right] {{$\mathrm{{GH}}_{{2}}$}};")
    lines.append(r"  \node[above] at (1.9,2.80) {Hopf column};")
    lines.append(r"\end{scope}")
    lines.append(r"\begin{scope}[xshift=5.35cm]")
    lines.append(r"  \draw[->] (0,0) -- (3.75,0) node[right] {$I_{\mathrm{app}}$};")
    lines.append(r"  \draw[->] (0,0) -- (0,2.75) node[above] {$\phi$};")
    for Iv in (-10, 15, 40):
        lines.append(rf"  \draw ({sx(Iv):.3f},0) -- ({sx(Iv):.3f},-0.05) node[below] {{${Iv}$}};")
    for pv in (0.0, 0.2, 0.4):
        lines.append(rf"  \draw (0,{sy(pv):.3f}) -- (-0.05,{sy(pv):.3f}) node[left] {{${pv:.1f}$}};")
    for idx, (Ib, pb) in enumerate(bts, start=1):
        anchor = "right" if idx == 1 else "above right"
        lines.append(rf"  \draw[thick] ({sx(Ib):.3f},0) -- ({sx(Ib):.3f},2.55);")
        lines.append(rf"  \draw[fill=white,thick] ({sx(Ib):.3f},{sy(pb):.3f}) circle (1.6pt) node[{anchor}] {{$\mathrm{{BT}}_{{{idx}}}$}};")
        lines.append(rf"  \node[above] at ({sx(Ib):.3f},2.55) {{$\mathrm{{SN}}_{{{idx}}}$}};")
    lines.append(r"  \node[above] at (1.8,2.80) {SNLC column};")
    lines.append(r"\end{scope}")
    lines.append(r"\end{tikzpicture}")
    sys.stdout.write("\n".join(lines) + "\n")


def emit_stepramp():
    sol_rest = solve_ivp(rhs_ml, (0, 500), [-36.0, 0.07], args=(60.0, HOPF_COL), method="DOP853", rtol=1e-9, atol=1e-11)
    y0 = sol_rest.y[:, -1]
    t_eval = np.linspace(0, 520, 521)
    sol_step = solve_ivp(rhs_ml, (0, 220), y0, args=(lambda t: 60.0 if t < 20.0 else 85.0, HOPF_COL),
                         method="DOP853", rtol=1e-9, atol=1e-11, max_step=0.5, t_eval=np.linspace(0, 220, 441))
    sol_ramp = solve_ivp(rhs_ml, (0, 520), y0, args=(lambda t: 60.0 + 25.0 * min(1.0, t / 500.0), HOPF_COL),
                         method="DOP853", rtol=1e-9, atol=1e-11, max_step=1.0, t_eval=t_eval)
    def coords(ts, vs, tmax, w=3.2):
        pts = [(t / tmax * w, (v + 58.0) / 100.0 * 2.1) for t, v in zip(ts, vs)]
        return " ".join(f"({x:.3f},{y:.3f})" for x, y in pts[::max(1, len(pts)//120)])
    def vy(v): return (v + 58.0) / 100.0 * 2.1
    lines = [
        r"\begin{tikzpicture}[line cap=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.85,-0.60) rectangle (8.30,2.55);",
        r"\begin{scope}",
        r"  \draw[->] (0,0) -- (3.35,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,2.25) node[above] {$V$};",
        rf"  \draw (0,{vy(-40):.3f}) -- (-0.05,{vy(-40):.3f}) node[left] {{$-40$}};",
        rf"  \draw (0,{vy(0):.3f}) -- (-0.05,{vy(0):.3f}) node[left] {{$0$}};",
        rf"  \draw (0,{vy(40):.3f}) -- (-0.05,{vy(40):.3f}) node[left] {{$40$}};",
        r"  \draw (0,0) -- (0,-0.05) node[below] {$0$};",
        rf"  \draw ({110/220*3.2:.3f},0) -- ({110/220*3.2:.3f},-0.05) node[below] {{$110$}};",
        rf"  \draw (3.200,0) -- (3.200,-0.05) node[below] {{$220$}};",
        rf"  \draw[thick] plot coordinates {{{coords(sol_step.t, sol_step.y[0], 220.0)}}};",
        r"  \node[above] at (1.6,2.15) {step $60\to 85$};",
        r"\end{scope}",
        r"\begin{scope}[xshift=4.35cm]",
        r"  \draw[->] (0,0) -- (3.35,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,2.25) node[above] {$V$};",
        rf"  \draw (0,{vy(-40):.3f}) -- (-0.05,{vy(-40):.3f}) node[left] {{$-40$}};",
        rf"  \draw (0,{vy(0):.3f}) -- (-0.05,{vy(0):.3f}) node[left] {{$0$}};",
        rf"  \draw (0,{vy(40):.3f}) -- (-0.05,{vy(40):.3f}) node[left] {{$40$}};",
        r"  \draw (0,0) -- (0,-0.05) node[below] {$0$};",
        rf"  \draw ({260/520*3.2:.3f},0) -- ({260/520*3.2:.3f},-0.05) node[below] {{$260$}};",
        rf"  \draw (3.200,0) -- (3.200,-0.05) node[below] {{$520$}};",
        rf"  \draw[thick] plot coordinates {{{coords(sol_ramp.t, sol_ramp.y[0], 520.0)}}};",
        r"  \node[above] at (1.75,2.15) {ramp $60\to 85$ ($500$ ms)};",
        r"\end{scope}",
        r"\end{tikzpicture}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


def write_svg_stepramp(path):
    """Animated SVG comparing step (fires) vs 500 ms ramp (stays subthreshold) in real model time."""
    sol_rest = solve_ivp(rhs_ml, (0, 500), [-36.0, 0.07], args=(60.0, HOPF_COL), method="DOP853", rtol=1e-9, atol=1e-11)
    y0 = sol_rest.y[:, -1]
    t_eval = np.linspace(0, 500, 251)
    s_step = solve_ivp(rhs_ml, (0, 500), y0, args=(lambda t: 60.0 if t < 20.0 else 85.0, HOPF_COL),
                       method="DOP853", rtol=1e-9, atol=1e-11, max_step=0.5, t_eval=t_eval)
    s_ramp = solve_ivp(rhs_ml, (0, 500), y0, args=(lambda t: 60.0 + 25.0 * min(1.0, t / 500.0), HOPF_COL),
                       method="DOP853", rtol=1e-9, atol=1e-11, max_step=1.0, t_eval=t_eval)
    def tx(t): return 52.0 + (t / 500.0) * 560.0
    def vy(v): return 208.0 - (v + 58.0) / 100.0 * 165.0
    def pth(ts, vs): return "M" + " L".join(f"{tx(t):.1f},{vy(v):.1f}" for t, v in zip(ts, vs))
    step_k = 3
    idxs = list(range(0, len(t_eval), step_k))
    if idxs[-1] != len(t_eval) - 1: idxs.append(len(t_eval) - 1)
    kt = ";".join(f"{t_eval[i] / 500.0:.4f}" for i in idxs)
    cxs = ";".join(f"{tx(t_eval[i]):.1f}" for i in idxs)
    cy_s = ";".join(f"{vy(s_step.y[0, i]):.1f}" for i in idxs)
    cy_r = ";".join(f"{vy(s_ramp.y[0, i]):.1f}" for i in idxs)
    axis_c = "#7b848e"
    dur = "8s"
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 650 250" width="650" height="250" role="img" aria-label="Morris-Lecar step versus slow ramp protocol ending at I_app = 85">',
        f'<g font-family="ui-sans-serif,system-ui,sans-serif" font-size="11" fill="{axis_c}">',
        '<text x="325" y="18" text-anchor="middle" font-weight="600">Step vs. 500 ms ramp, both ending at I<tspan dy="3" font-size="8">app</tspan><tspan dy="-3"> = 85 (Hopf column)</tspan></text>',
        f'<line x1="52" y1="208" x2="622" y2="208" stroke="{axis_c}" stroke-width="1"/>',
        f'<line x1="52" y1="208" x2="52" y2="38" stroke="{axis_c}" stroke-width="1"/>',
        '<text x="627" y="212">t</text><text x="48" y="32" text-anchor="middle">V</text>',
    ]
    for tv in (0, 100, 200, 300, 400, 500):
        parts.append(f'<text x="{tx(tv):.1f}" y="224" text-anchor="middle">{tv}</text>')
    for vv in (-40, -20, 0, 20):
        parts.append(f'<text x="44" y="{vy(vv)+4:.1f}" text-anchor="end">{vv}</text>')
    parts.append(f'<path d="{pth(t_eval, s_step.y[0])}" fill="none" stroke="#c45ab3" stroke-width="2.0"/>')
    parts.append(f'<path d="{pth(t_eval, s_ramp.y[0])}" fill="none" stroke="#21918c" stroke-width="2.0" stroke-dasharray="6,4"/>')
    parts.append(f'<circle cx="{tx(0):.1f}" cy="{vy(s_step.y[0,0]):.1f}" r="5" fill="#c45ab3" stroke="#57606a" stroke-width="1.2">'
                 f'<animate attributeName="cx" values="{cxs}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
                 f'<animate attributeName="cy" values="{cy_s}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></circle>')
    parts.append(f'<circle cx="{tx(0):.1f}" cy="{vy(s_ramp.y[0,0]):.1f}" r="5" fill="#21918c" stroke="#57606a" stroke-width="1.2">'
                 f'<animate attributeName="cx" values="{cxs}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
                 f'<animate attributeName="cy" values="{cy_r}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></circle>')
    parts.append('<text x="330" y="242" text-anchor="middle" font-size="10">Solid magenta = step at t = 20 ms (fires); dashed teal = 500 ms linear ramp (stays subthreshold).</text>')
    parts.append('</g></svg>\n')
    with open(path, "w") as f:
        f.write("\n".join(parts))
    print(f"wrote {path}", file=sys.stderr)


def emit_hopf_bif():
    """Computed Hopf-column equilibrium branch + stable periodic-orbit V_min/V_max envelope (phi=0.04)."""
    # Equilibrium curve I(V)
    vs = np.linspace(-40.0, 18.0, 300)
    eq_pts = []
    for v in vs:
        I = I_of_V(v, HOPF_COL)
        a, _, _, d = jacobian(v, HOPF_COL, 0.04)
        if 70.0 <= I <= 235.0:
            eq_pts.append((I, v, a + d))
    eq_l = [p for p in eq_pts if p[0] <= 93.86]
    eq_m = [p for p in eq_pts if 93.86 <= p[0] <= 212.02]
    eq_r = [p for p in eq_pts if p[0] >= 212.02]

    # Stable cycle continuation down from 150 and up from 150
    def cont(Is):
        y = [0.0, 0.3]
        out = []
        for I in Is:
            sol = solve_ivp(rhs_ml, (0, 550), y, args=(I, HOPF_COL), method="DOP853", rtol=1e-7, atol=1e-9, max_step=0.5)
            y = sol.y[:, -1]
            tail = sol.y[0, sol.t > 320]
            if float(tail.max() - tail.min()) > 5.0:
                out.append((I, float(tail.min()), float(tail.max())))
            else:
                break
        return out

    dn = cont(np.concatenate([np.linspace(150, 96, 12), np.linspace(94, 88.3, 12)]))[::-1]
    up = cont(np.concatenate([np.linspace(150, 206, 12), np.linspace(208, 215.5, 10), np.linspace(216.0, 217.0, 11)]))
    cyc = dn + up[1:]

    def hx(I): return (I - 70.0) / 165.0 * 6.0
    def hy(v): return (v + 60.0) / 102.0 * 3.4
    def c2(ps): return " ".join(f"({hx(p[0]):.3f},{hy(p[1]):.3f})" for p in ps)

    lines = [
        r"\begin{tikzpicture}[line cap=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.85,-0.65) rectangle (7.00,3.85);",
        r"  \draw[->] (0,0) -- (6.20,0) node[right] {$I_{\mathrm{app}}$};",
        r"  \draw[->] (0,0) -- (0,3.55) node[above] {$V$};",
    ]
    for Iv in (90, 130, 170, 210):
        lines.append(rf"  \draw ({hx(Iv):.3f},0) -- ({hx(Iv):.3f},-0.05) node[below] {{${Iv}$}};")
    for vv in (-40, 0, 40):
        lines.append(rf"  \draw (0,{hy(vv):.3f}) -- (-0.05,{hy(vv):.3f}) node[left] {{${vv}$}};")
    lines.append(rf"  \draw[thick] plot coordinates {{{c2(eq_l[::2])}}};")
    lines.append(rf"  \draw[thick,dashed] plot coordinates {{{c2(eq_m[::4])}}};")
    lines.append(rf"  \draw[thick] plot coordinates {{{c2(eq_r[::2])}}};")
    lines.append(rf"  \draw[thick,black!75] plot coordinates {{{c2([(p[0], p[2]) for p in cyc])}}};")
    lines.append(rf"  \draw[thick,black!75] plot coordinates {{{c2([(p[0], p[1]) for p in cyc])}}};")
    # Hopf markers (open circles)
    for Ih, vh, lab, pos in ((93.86, -25.27, "H_{1}", "below"), (212.02, 7.80, "H_{2}", "above right")):
        lines.append(rf"  \draw[fill=white,thick] ({hx(Ih):.3f},{hy(vh):.3f}) circle (1.6pt) node[{pos}] {{${lab}$}};")
    lines.append(r"\end{tikzpicture}")
    sys.stdout.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fig", choices=["codim2", "stepramp", "hopf_bif"])
    ap.add_argument("--svg-stepramp")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        run_check()
    if args.svg_stepramp:
        write_svg_stepramp(args.svg_stepramp)
    if args.fig == "codim2":
        emit_codim2()
    elif args.fig == "stepramp":
        emit_stepramp()
    elif args.fig == "hopf_bif":
        emit_hopf_bif()
    elif not (args.check or args.svg_stepramp):
        ap.error("specify --fig, --svg-stepramp, or --check")


if __name__ == "__main__":
    main()
