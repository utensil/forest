"""Mixed-mode oscillations in the 3D pituitary lactotroph model.

Paper: Teka, Tabak, Vo, Wechselberger, and Bertram (2011),
J. Math. Neurosci. 1:12, Section 2 and Table 1, p. 4.
Parameters: C_m = 5 pF, g_Ca = 2 nS, V_Ca = 50 mV, v_m = -20 mV,
s_m = 12 mV, g_K = 4 nS (MMO) or 5.1 nS (tonic spiking), V_K = -75 mV,
v_n = -5 mV, s_n = 10 mV, tau_n = 43 ms, g_KCa = 1.7 nS, k_s = 0.5 uM,
g_BK = 0.4 nS, v_b = -20 mV, s_b = 5.6 mV, f_c = 0.01,
alpha = 0.0015 uM/fC, k_c = 0.16 ms^-1.

--fig mmo (fnip-0196): left panel (c in [0.23, 0.38], V in [-75, 10],
width 5.4, height 3.2) draws one periodic 2^3 mixed-mode orbit at
g_K = 4 nS projected onto (c, V) with the fold lines V^- and V^+ and
the folded node on L^+; right panel (t in [0, 1400] ms, width 4.6)
stacks the V(t) traces for g_K = 4 nS (upper, 2^3 MMO) and g_K = 5.1 nS
(lower, tonic spiking). Classical RK4 with h = 0.1 ms after an 8000 ms
transient.
"""
import math
import re
import sys
from pathlib import Path

CM, GCA, VCA, VM, SM = 5.0, 2.0, 50.0, -20.0, 12.0
VK, VN, SN, TAUN = -75.0, -5.0, 10.0, 43.0
GKCA, KS, GBK, VB, SB = 1.7, 0.5, 0.4, -20.0, 5.6
FC, ALPHA, KC = 0.01, 0.0015, 0.16


def sig(v, v0, s):
    return 1.0 / (1.0 + math.exp((v0 - v) / s))


def ica(v):
    return GCA * sig(v, VM, SM) * (v - VCA)


def sinf(c):
    return c * c / (c * c + KS * KS)


def fast_f(v, n, c, gk):
    return -(ica(v) + gk * n * (v - VK) + GKCA * sinf(c) * (v - VK) + GBK * sig(v, VB, SB) * (v - VK))


def rhs(v, n, c, gk):
    return (
        fast_f(v, n, c, gk) / CM,
        (sig(v, VN, SN) - n) / TAUN,
        -FC * (ALPHA * ica(v) + KC * c),
    )


def rk4(v, n, c, h, gk):
    k1 = rhs(v, n, c, gk)
    k2 = rhs(v + 0.5 * h * k1[0], n + 0.5 * h * k1[1], c + 0.5 * h * k1[2], gk)
    k3 = rhs(v + 0.5 * h * k2[0], n + 0.5 * h * k2[1], c + 0.5 * h * k2[2], gk)
    k4 = rhs(v + h * k3[0], n + h * k3[1], c + h * k3[2], gk)
    return (
        v + h * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]) / 6.0,
        n + h * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]) / 6.0,
        c + h * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2]) / 6.0,
    )


def n_crit(v, c, gk):
    return -(ica(v) / (v - VK) + GKCA * sinf(c) + GBK * sig(v, VB, SB)) / gk


def fv_on_crit(v, c, gk):
    n = n_crit(v, c, gk)
    h = 1e-5
    return (fast_f(v + h, n, c, gk) - fast_f(v - h, n, c, gk)) / (2.0 * h)


def fold_voltages(gk=4.0):
    roots = []
    v = -65.0
    prev = fv_on_crit(v, 0.25, gk)
    while v < 10.0:
        v2 = v + 0.1
        cur = fv_on_crit(v2, 0.25, gk)
        if prev * cur <= 0:
            a, b = v, v2
            for _ in range(70):
                m = 0.5 * (a + b)
                if fv_on_crit(a, 0.25, gk) * fv_on_crit(m, 0.25, gk) <= 0:
                    b = m
                else:
                    a = m
            roots.append(0.5 * (a + b))
        v, prev = v2, cur
    return roots


def desing_flow(v, c, gk=4.0):
    n = n_crit(v, c, gk)
    h = 1e-6
    fc_ = (fast_f(v, n, c + h, gk) - fast_f(v, n, c - h, gk)) / (2.0 * h)
    fn_ = (fast_f(v, n + h, c, gk) - fast_f(v, n - h, c, gk)) / (2.0 * h)
    fv_ = (fast_f(v + h, n, c, gk) - fast_f(v - h, n, c, gk)) / (2.0 * h)
    gc = -FC * (ALPHA * ica(v) + KC * c)
    gn = (sig(v, VN, SN) - n) / TAUN
    return fc_ * gc + fn_ * gn, -fv_ * gc


def folded_node_upper(gk=4.0):
    v_lo, v_hi = fold_voltages(gk)
    lo, hi = 0.01, 2.0
    for _ in range(70):
        m = 0.5 * (lo + hi)
        if desing_flow(v_hi, lo, gk)[0] * desing_flow(v_hi, m, gk)[0] <= 0:
            hi = m
        else:
            lo = m
    cp = 0.5 * (lo + hi)
    h = 1e-6
    j11 = (desing_flow(v_hi + h, cp, gk)[0] - desing_flow(v_hi - h, cp, gk)[0]) / (2 * h)
    j12 = (desing_flow(v_hi, cp + h, gk)[0] - desing_flow(v_hi, cp - h, gk)[0]) / (2 * h)
    j21 = (desing_flow(v_hi + h, cp, gk)[1] - desing_flow(v_hi - h, cp, gk)[1]) / (2 * h)
    j22 = (desing_flow(v_hi, cp + h, gk)[1] - desing_flow(v_hi, cp - h, gk)[1]) / (2 * h)
    tr = j11 + j22
    det = j11 * j22 - j12 * j21
    disc = tr * tr - 4.0 * det
    if not (disc > 0 and tr < 0 and det > 0):
        raise SystemExit("upper folded singularity is not an attracting folded node")
    l1 = 0.5 * (tr - math.sqrt(disc))
    l2 = 0.5 * (tr + math.sqrt(disc))
    mu = l2 / l1
    inv_mu = 1.0 / mu
    if abs(inv_mu - round(inv_mu)) < 1e-3:
        raise SystemExit("folded node lies on integer resonance")
    smax = int(math.floor((mu + 1.0) / (2.0 * mu)))
    return v_lo, v_hi, cp, mu, smax


def arc_resample(pts, count, closed=False):
    dist = [0.0]
    for i in range(1, len(pts)):
        dist.append(dist[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    total = dist[-1]
    out = []
    j = 0
    for k in range(count):
        target = total * k / (count - 1)
        while j + 1 < len(dist) - 1 and dist[j + 1] < target:
            j += 1
        span = dist[j + 1] - dist[j]
        a = 0.0 if span == 0 else (target - dist[j]) / span
        out.append((pts[j][0] + a * (pts[j + 1][0] - pts[j][0]), pts[j][1] + a * (pts[j + 1][1] - pts[j][1])))
    if closed:
        out[-1] = out[0]
    return out


def mmo_lists():
    v_lo, v_hi, cp, mu, smax = folded_node_upper(4.0)
    clo, chi, vlo, vhi = 0.23, 0.38, -75.0, 10.0
    pw, ph = 5.4, 3.2
    tw = 4.6

    lx = lambda c: (c - clo) / (chi - clo) * pw
    ly = lambda v: (v - vlo) / (vhi - vlo) * ph
    tx = lambda t: t / 1400.0 * tw
    ty_hi = lambda v: 1.80 + (v - vlo) / (vhi - vlo) * 1.40
    ty_lo = lambda v: (v - vlo) / (vhi - vlo) * 1.40

    h = 0.1
    v, n, c = -60.0, 0.05, 0.25
    for _ in range(int(8000 / h)):
        v, n, c = rk4(v, n, c, h, 4.0)
    raw = []
    for k in range(int(2200 / h)):
        v, n, c = rk4(v, n, c, h, 4.0)
        raw.append((k * h, v, n, c))
    mins = [
        i
        for i in range(1, len(raw) - 1)
        if raw[i][1] < -69.5 and raw[i][1] <= raw[i - 1][1] and raw[i][1] < raw[i + 1][1]
    ]
    seg = raw[mins[0] : mins[1] + 1]
    peaks = [seg[i][1] for i in range(1, len(seg) - 1) if seg[i][1] > seg[i - 1][1] and seg[i][1] > seg[i + 1][1]]
    n_large = sum(1 for p in peaks if p > -5.0)
    n_small = sum(1 for p in peaks if -25.0 < p < -10.0)
    if not (n_large == 2 and n_small == 3 and n_small <= smax):
        raise SystemExit(f"unexpected MMO signature: {n_large}^{n_small}, smax={smax}")

    proj = [(lx(p[3]), ly(p[1])) for p in seg]
    proj.append(proj[0])
    proj_pts = arc_resample(proj, 180, closed=True)

    t0 = raw[mins[0]][0]
    mmo_trc = [(tx(p[0] - t0), ty_hi(p[1])) for p in raw[mins[0] :] if p[0] - t0 <= 1400.0]
    mmo_pts = arc_resample(mmo_trc, 200)

    v, n, c = -60.0, 0.05, 0.25
    for _ in range(int(8000 / h)):
        v, n, c = rk4(v, n, c, h, 5.1)
    raw2 = []
    for k in range(int(1400 / h) + 1):
        v, n, c = rk4(v, n, c, h, 5.1)
        raw2.append((k * h, v, n, c))
    peaks2 = [raw2[i][1] for i in range(1, len(raw2) - 1) if raw2[i][1] > raw2[i - 1][1] and raw2[i][1] > raw2[i + 1][1]]
    small2 = sum(1 for p in peaks2 if -25.0 < p < -10.0)
    if small2 != 0 or len(peaks2) < 6:
        raise SystemExit(f"unexpected tonic regime at g_K=5.1: peaks={len(peaks2)}, small={small2}")
    tonic_pts = arc_resample([(tx(p[0]), ty_lo(p[1])) for p in raw2], 180)

    print("author-check upper fold carries attracting folded node with non-integer 1/mu", file=sys.stderr)
    print("author-check g_K=4 yields 2^3 mixed-mode burst within folded-node bound", file=sys.stderr)
    print("author-check g_K=5.1 yields tonic spiking with zero small oscillations", file=sys.stderr)
    return [proj_pts, mmo_pts, tonic_pts]


FIGS = {"mmo": ("fnip-0196.tree", mmo_lists)}


def trees_dir():
    if "--trees" in sys.argv:
        return Path(sys.argv[sys.argv.index("--trees") + 1])
    candidate = Path(__file__).resolve().parents[3] / "trees"
    if candidate.is_dir():
        return candidate
    raise SystemExit("pass --trees DIR")


def published(tree):
    text = (trees_dir() / tree).read_text()
    out = []
    for body in re.findall(r"plot coordinates \{([^{}]*)\}", text):
        out.append([(float(a), float(b)) for a, b in re.findall(r"\(([+-]?\d+\.\d+)\s*,\s*([+-]?\d+\.\d+)\)", body)])
    return out


def deviation(got, pub):
    if len(got) != len(pub):
        return None
    worst = 0.0
    for (a, b), (c, d) in zip(got, pub):
        worst = max(worst, abs(round(a, 3) - c), abs(round(b, 3) - d))
    return worst


def check_all():
    failed = 0
    for name, (tree, builder) in FIGS.items():
        got = builder()
        pub = published(tree)
        if len(got) != len(pub):
            print("FAIL", name, "lists", len(got), len(pub))
            failed += 1
            continue
        worst = 0.0
        bad = False
        for i, (g, p) in enumerate(zip(got, pub)):
            m = deviation(g, p)
            if m is None or m > 0.01 + 1e-9:
                print("FAIL", name, i, m)
                bad = True
                break
            worst = max(worst, m)
        if bad:
            failed += 1
        else:
            print("check", name, tree, "lists", len(got), "max", f"{worst:.4f}")
    return failed


def main():
    args = sys.argv[1:]
    if "--check" in args:
        sys.exit(check_all())
    if "--fig" in args:
        name = args[args.index("--fig") + 1]
        for pts in FIGS[name][1]():
            body = " ".join("({:.3f},{:.3f})".format(x, y) for x, y in pts)
            print("plot coordinates {" + body + "}")
        return
    raise SystemExit("use --fig or --check")


if __name__ == "__main__":
    main()
