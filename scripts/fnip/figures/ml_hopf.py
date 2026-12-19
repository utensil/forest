"""Morris-Lecar figures, Hopf column of Table 3.1.

Book: Ermentrout and Terman, (3.1), Table 3.1 Hopf column, p. 51.
Parameters: phi = 0.04, g_Ca = 4.4, V3 = 2, V4 = 30, E_Ca = 120,
E_K = -84, E_L = -60, g_K = 8, g_L = 2, V1 = -1.2, V2 = 18, C = 20.

--fig orbit (fnip-0011): classical RK4, h = 0.01 ms, from (0, n_R) at
I_app = 60, sampled every 1 ms on [0, 80]. Orbit x = 3.5 + V/20,
y = 5.818 n. Trace x = 0.075 t, y = 1.517 + 0.02165 V.
--fig nullclines (fnip-0017): closed-form nullclines at Delta V = 1 mV
on V in [-72, 46], n in [0, 0.58], axis width 6.05 and height 3.25.
Orbits at I_app = 60 from (0, n_R) for 80 ms and from (-50, 0.2) for
45 ms, and at I_app = 100 from (-60, 0.25) for 100 ms, classical RK4,
h = 0.01, sampled every 1 ms. The periodic orbit is one return at
I_app = 100 after a 450 ms transient, h = 0.02, kept every 50 steps,
closed by repeating the first point.
--fig equilibrium (fnip-0084): equilibrium voltage against I_app from
0 to 250 at step 2, split at the printed 94 and 212.
x = 0.0224 I, y = 0.159 + (V + 60) * 0.03175.
--fig foci (fnip-0037): the linearization at each focus, sampled on a
uniform time grid. At I_app = 60 the two solutions start at
displacements (2, 0) and (-1.5, 0) and run to 150 ms (80 and 70
points); the middle drawing is the voltage of the first of those.
At I_app = 100 the solutions start at (0.4, 0) and (-0.3, 0) and run
to 80 ms and 70 ms (90 and 70 points).
--fig spiral (fnip-0046): both curves start at displacement (2, 0).
The sample times are 0 and then 0.025 * (1 + 53 j) ms. The upper
curve is the exact linearization. The lower curve is classical RK4
with h = 0.025.
--fig cycle (fnip-0056): at I_app = 100. The transient starts at
(-60, 0.05), classical RK4, h = 0.05, for 70 ms, then 100 evenly
indexed samples. The periodic orbit is one return after a 300 ms
transient, h = 0.02, reduced to 140 samples; the voltage drawing is
two returns, reduced to 180 samples. The zoom is the orbit from
(V* + 1.2, n*) until it leaves the window, h = 0.02, reduced to 80
samples. The dashed ellipse is the curve
V = V* + 0.6324 cos theta + 0.7804 sin theta,
n = n* + 0.004 cos theta, 81 equally spaced angles.
--fig bistable (fnip-0102): phase plane at I_app = 90. Nullclines use
the same window and step as --fig nullclines. The outer orbit is one
return of the upcrossing of V* after a 400 ms transient from (0, 0.4),
classical RK4, h = 0.02, reduced to 120 samples and closed. The inner
orbit is the same section run backward from (V* + 4, n*) after 900 ms,
then reversed so the sample order is forward time, reduced to 80 samples
and closed. Stderr reports the stability signs and no prose decimal.

The prose does not print the decimals this script reports.
--fig critical (fnip-0167): the voltage nullcline at I_app = 100,
split at the two zeros of d(V-dot)/dV. Solid branches are the
outer ones. The dashed branch is the middle one. Horizontal
arrows lie on n = 0.3 and n = 0.5, both chosen for the drawing.
Stderr reports only the qualitative signs.
--fig relaxation (fnip-0182): the critical manifold at I_app = 100
on V in [-72, 56], n in [0, 0.58] (left panel, width 5.4, height 3.2),
overlaid with the stable limit cycles at phi = 0.04, 0.01, and 0.0025
(departures from Table 3.1 along the phi-axis of Fig. 3.4c), integrated
by classical RK4 with h = 0.05 ms after a transient of 24/phi ms and
sampled by arc length over one return of V = 0; right panel (width 4.6,
height 3.2) draws V(t/T) over one normalized period anchored with the
upward crossing of V = 0 at t/T = 0.2. Stderr reports the qualitative
convergence and knee-gap shrinking checks.
--fig canard (fnip-0189): phase plane of the Hopf column at I_app = 85
(phi = 0.04, left panel V in [-65, 50], n in [0, 0.54], width 5.4,
height 3.2) showing the critical manifold, the repelling slow manifold
integrated backward from the right fold (h = -0.02 ms), the step orbit
from rest at I_app = 60 (140 ms), and the 500 ms linear ramp from 60 to
85 (plus 50 ms hold); right panel (zoom V in [-56, 36], n in [0.04,
0.52], width 4.6, height 3.2) shows the repelling slow manifold and two
complete orbits starting on V = V_rest(60) straddling it by +/-1e-4 in n
without clipping.
"""
import math
import re
import sys
from pathlib import Path

PHI, GCA, V3, V4 = 0.04, 4.4, 2.0, 30.0
ECA, EK, EL = 120.0, -84.0, -60.0
GK, GL, V1, V2, CM = 8.0, 2.0, -1.2, 18.0, 20.0
VLO, VHI, NLO, NHI = -72.0, 46.0, 0.0, 0.58
WIDTH, HEIGHT = 6.05, 3.25


def minf(v):
    import math
    return 0.5 * (1 + math.tanh((v - V1) / V2))


def ninf(v):
    import math
    return 0.5 * (1 + math.tanh((v - V3) / V4))


def tau(v):
    import math
    return 1.0 / math.cosh((v - V3) / (2 * V4))


def ionic(v, n):
    return GL * (v - EL) + GK * n * (v - EK) + GCA * minf(v) * (v - ECA)


def field(v, n, current):
    return (current - ionic(v, n)) / CM, PHI * (ninf(v) - n) / tau(v)


def rk4(v, n, current, h):
    k1 = field(v, n, current)
    k2 = field(v + 0.5 * h * k1[0], n + 0.5 * h * k1[1], current)
    k3 = field(v + 0.5 * h * k2[0], n + 0.5 * h * k2[1], current)
    k4 = field(v + h * k3[0], n + h * k3[1], current)
    return (
        v + h * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]) / 6,
        n + h * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]) / 6,
    )


def eq_v(current, lo=-80.0, hi=60.0):
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if (ionic(lo, ninf(lo)) - current) * (ionic(mid, ninf(mid)) - current) <= 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def xm(v):
    return (v - VLO) / (VHI - VLO) * WIDTH


def ym(n):
    return (n - NLO) / (NHI - NLO) * HEIGHT


def n_of_v(v, current):
    return (current - GL * (v - EL) - GCA * minf(v) * (v - ECA)) / (GK * (v - EK))


def null_curve(current, kind):
    pts = []
    v = VLO
    while v <= VHI + 1e-9:
        y = ninf(v) if kind == "n" else n_of_v(v, current)
        if NLO <= y <= NHI:
            pts.append((xm(v), ym(y)))
        v += 1.0
    return pts


def integrate(v, n, current, h, span, every):
    pts = [(v, n)]
    steps = int(round(span / h))
    stride = int(round(every / h))
    for i in range(steps):
        v, n = rk4(v, n, current, h)
        if (i + 1) % stride == 0:
            pts.append((v, n))
    return pts


def periodic():
    ve = eq_v(100)
    ne = ninf(ve)
    v, n = 0.0, ne
    h = 0.02
    for _ in range(int(round(450 / h))):
        v, n = rk4(v, n, 100, h)
    raw = []
    prev = v
    idx = []
    t = 0.0
    while len(idx) < 2 and t < 300:
        v, n = rk4(v, n, 100, h)
        t += h
        raw.append((v, n))
        if prev < ve <= v:
            idx.append(len(raw) - 1)
        prev = v
    cycle = raw[idx[0] : idx[1] + 1 : 50]
    if cycle[-1] != raw[idx[1]]:
        cycle.append(raw[idx[1]])
    cycle.append(cycle[0])
    return [(xm(v), ym(n)) for v, n in cycle]


def orbit_lists():
    nr = ninf(eq_v(60))
    v, n = 0.0, nr
    orb, trc = [], []
    for k in range(0, 8001):
        if k % 100 == 0:
            t = k * 0.01
            orb.append((3.5 + v / 20.0, 5.818 * n))
            trc.append((0.075 * t, 1.517 + 0.02165 * v))
        if k == 8000:
            break
        v, n = rk4(v, n, 60, 0.01)
    return [orb, trc]


def nullcline_lists():
    nr = ninf(eq_v(60))
    spike = integrate(0.0, nr, 60, 0.01, 80, 1.0)
    quiet = integrate(-50.0, 0.2, 60, 0.01, 45, 1.0)
    trans = integrate(-60.0, 0.25, 100, 0.01, 100, 1.0)
    return [
        null_curve(60, "v"),
        null_curve(60, "n"),
        [(xm(v), ym(n)) for v, n in spike],
        [(xm(v), ym(n)) for v, n in quiet],
        null_curve(100, "v"),
        null_curve(100, "n"),
        periodic(),
        [(xm(v), ym(n)) for v, n in trans],
    ]


def fv_along(v, current=100.0):
    n = n_of_v(v, current)
    h = 1e-4
    return (field(v + h, n, current)[0] - field(v - h, n, current)[0]) / (2 * h)


def critical_knees(current=100.0):
    knees = []
    v = -70.0
    prev_s = fv_along(v, current)
    while v < 45.0:
        v2 = v + 0.1
        s = fv_along(v2, current)
        if prev_s * s < 0:
            a, b = v, v2
            for _ in range(80):
                m = 0.5 * (a + b)
                if fv_along(a, current) * fv_along(m, current) <= 0:
                    b = m
                else:
                    a = m
            knees.append(0.5 * (a + b))
        v, prev_s = v2, s
    return knees


def critical_branch(v0, v1, current=100.0):
    pts = []
    v = v0
    while v <= v1 + 1e-9:
        y = n_of_v(v, current)
        if NLO <= y <= NHI:
            pts.append((xm(v), ym(y)))
        v += 1.0
    y1 = n_of_v(v1, current)
    if NLO <= y1 <= NHI:
        end = (xm(v1), ym(y1))
        if not pts or abs(pts[-1][0] - end[0]) > 1e-9 or abs(pts[-1][1] - end[1]) > 1e-9:
            pts.append(end)
    return pts


def critical_hits(nstar, current=100.0):
    hits = []
    v = VLO
    prev = n_of_v(v, current) - nstar
    while v < VHI - 1e-9:
        v2 = min(VHI, v + 0.25)
        cur = n_of_v(v2, current) - nstar
        if prev == 0 or prev * cur < 0:
            a, b = v, v2
            for _ in range(60):
                m = 0.5 * (a + b)
                if (n_of_v(a, current) - nstar) * (n_of_v(m, current) - nstar) <= 0:
                    b = m
                else:
                    a = m
            hits.append(0.5 * (a + b))
        v, prev = v2, cur
    return hits


def critical_arrows(nstar, current=100.0):
    out = []
    for z in critical_hits(nstar, current):
        for side in (-1, 1):
            flow = field(z + side, nstar, current)[0]
            if flow > 0:
                a, b = (z - 8.0, z - 2.0) if side < 0 else (z + 2.0, z + 8.0)
            else:
                a, b = (z - 2.0, z - 8.0) if side < 0 else (z + 8.0, z + 2.0)
            if min(a, b) < VLO or max(a, b) > VHI:
                raise SystemExit("critical arrow leaves the window")
            out.append([(xm(a), ym(nstar)), (xm(b), ym(nstar))])
    return out


def critical_lists():
    current = 100.0
    knees = critical_knees(current)
    if len(knees) != 2:
        raise SystemExit("critical manifold does not have two folds")
    left, right = knees
    for z in knees:
        n = n_of_v(z, current)
        fvv = (fv_along(z + 1e-3, current) - fv_along(z - 1e-3, current)) / 2e-3
        fn = (field(z, n + 1e-4, current)[0] - field(z, n - 1e-4, current)[0]) / 2e-4
        g = (ninf(z) - n) / tau(z)
        if abs(fvv) < 1e-4 or abs(fn) < 1e-4 or abs(g) < 1e-4:
            raise SystemExit("fold nondegeneracy failed")
    mid = 0.5 * (left + right)
    if not (
        fv_along(left - 10.0, current) < 0
        and fv_along(mid, current) > 0
        and fv_along(right + 10.0, current) < 0
    ):
        raise SystemExit("branch stability is not outer attracting")
    if len(critical_hits(0.3, current)) != 3 or len(critical_hits(0.5, current)) != 1:
        raise SystemExit("fiber intersection count changed")
    print("author-check two generic folds", file=sys.stderr)
    print("author-check outer attracting, middle repelling", file=sys.stderr)
    return [
        critical_branch(VLO, left, current),
        critical_branch(left, right, current),
        critical_branch(right, VHI, current),
        *critical_arrows(0.3, current),
        *critical_arrows(0.5, current),
    ]


def equilibrium_lists():
    def x_of(current):
        return current * 0.0224

    def y_of(v):
        return 0.159 + (v + 60) * 0.03175

    segs = [[], [], []]
    current = 0.0
    while current <= 250 + 1e-9:
        v = eq_v(current, -80, 80)
        pt = (x_of(current), y_of(v))
        if current <= 94:
            segs[0].append(pt)
        if 94 <= current <= 212:
            segs[1].append(pt)
        if current >= 212:
            segs[2].append(pt)
        current += 2.0
    return segs


def jacobian(v, n):
    mp = 0.5 * (1 - math.tanh((v - V1) / V2) ** 2) / V2
    np_ = 0.5 * (1 - math.tanh((v - V3) / V4) ** 2) / V4
    u = (v - V3) / (2 * V4)
    ch = math.cosh(u)
    return (
        (-GL - GK * n - GCA * minf(v) - GCA * mp * (v - ECA)) / CM,
        -GK * (v - EK) / CM,
        PHI * np_ * ch,
        -PHI * ch,
    )


def linear_at(jac, y0, times):
    a, b, c, d = jac
    tr = a + d
    det = a * d - b * c
    alpha = tr / 2
    omega = math.sqrt(4 * det - tr * tr) / 2

    def step(y, h):
        ea = math.exp(alpha * h)
        co = math.cos(omega * h)
        si = math.sin(omega * h) / omega
        return (
            ea * ((co + si * (a - alpha)) * y[0] + si * b * y[1]),
            ea * (si * c * y[0] + (co + si * (d - alpha)) * y[1]),
        )

    y = y0
    prev = 0.0
    out = []
    for t in times:
        y = step(y, t - prev)
        prev = t
        out.append(y)
    return out


def foci_lists():
    vr, nr = eq_v(60), ninf(eq_v(60))
    ve, ne = eq_v(100), ninf(eq_v(100))
    j60 = jacobian(vr, nr)
    j100 = jacobian(ve, ne)

    def grid(n, span):
        return [span * i / (n - 1) for i in range(n)]

    x60 = lambda dv: 3.100 + 1.2915 * dv
    y60 = lambda dn: 1.575 + 562.5 * dn
    x100 = lambda dv: 3.100 + 2.067 * dv
    y100 = lambda dn: 1.938 + 242.5 * dn
    xt = lambda t: t * 6.2 / 150
    yt = lambda dv: 0.424 + 0.8475 * dv
    a = linear_at(j60, (2.0, 0.0), grid(80, 150))
    b = linear_at(j60, (-1.5, 0.0), grid(70, 150))
    c = linear_at(j60, (2.0, 0.0), grid(110, 150))
    d = linear_at(j100, (0.4, 0.0), grid(90, 80))
    e = linear_at(j100, (-0.3, 0.0), grid(70, 70))
    return [
        [(x60(p[0]), y60(p[1])) for p in a],
        [(x60(p[0]), y60(p[1])) for p in b],
        [(xt(t), yt(p[0])) for t, p in zip(grid(110, 150), c)],
        [(x100(p[0]), y100(p[1])) for p in d],
        [(x100(p[0]), y100(p[1])) for p in e],
    ]


def spiral_lists():
    vr = eq_v(60)
    nr = ninf(vr)
    times = [0.0] + [0.025 * (1 + 53 * j) for j in range(121)]
    linear = linear_at(jacobian(vr, nr), (2.0, 0.0), times)
    v, n = vr + 2.0, nr
    nonlinear = [(2.0, 0.0)]
    prev = 0
    for t in times[1:]:
        steps = int(round((t - prev) / 0.025))
        for _ in range(steps):
            v, n = rk4(v, n, 60, 0.025)
        nonlinear.append((v - vr, n - nr))
        prev = t
    x = lambda dv: 0.840 + 2.4 * dv
    y = lambda dn: 0.262 + 1049.5 * dn
    return [
        [(x(p[0]), y(p[1])) for p in linear],
        [(x(p[0]), y(p[1])) for p in nonlinear],
    ]


def decimate(seq, count):
    if len(seq) == count:
        return list(seq)
    step = (len(seq) - 1) / (count - 1)
    return [seq[int(round(i * step))] for i in range(count)]


def cycle_lists():
    ve, ne = eq_v(100), ninf(eq_v(100))

    def xv(v):
        return (v + 70) / 150 * 6

    def yn(n):
        return n * 3.2

    def xz(v):
        return (v + 26) / 8 * 6

    def yz(n):
        return (n - 0.145) / 0.030 * 3

    def xt(t):
        return t / 170 * 6

    def yv(v):
        return (v + 60) / 110 * 3

    v, n = -60.0, 0.05
    trail = [(v, n)]
    for _ in range(int(round(70 / 0.05))):
        v, n = rk4(v, n, 100, 0.05)
        trail.append((v, n))
    transient = [(xv(v), yn(n)) for v, n in decimate(trail, 100)]

    v, n = ve + 1.2, ne
    for _ in range(int(round(300 / 0.02))):
        v, n = rk4(v, n, 100, 0.02)
    raw = []
    prev = v
    crosses = []
    t = 0.0
    while len(crosses) < 3 and t < 250:
        v, n = rk4(v, n, 100, 0.02)
        t += 0.02
        raw.append((t, v, n))
        if prev < ve <= v:
            crosses.append(len(raw) - 1)
        prev = v
    seg = raw[crosses[-2] : crosses[-1] + 1]
    cycle = [(xv(p[1]), yn(p[2])) for p in decimate(seg, 140)]
    vt = [(p[0] - seg[0][0], p[1]) for p in seg]
    period = vt[-1][0]
    vt2 = vt + [(period + p[0], p[1]) for p in vt[1:]]
    voltage = [(xt(p[0]), yv(p[1])) for p in decimate(vt2, 180)]

    ellipse = []
    for k in range(81):
        theta = 2 * math.pi * k / 80
        vv = ve + 0.6324 * math.cos(theta) + 0.7804 * math.sin(theta)
        nn = ne + 0.004 * math.cos(theta)
        ellipse.append((xz(vv), yz(nn)))

    v, n = ve + 1.2, ne
    zoom_raw = [(v, n)]
    for _ in range(int(200 / 0.02)):
        v, n = rk4(v, n, 100, 0.02)
        if v < -26 or n < 0.145 or n > 0.175:
            break
        zoom_raw.append((v, n))
    zoom = [(xz(v), yz(n)) for v, n in decimate(zoom_raw, 80)]
    return [transient, cycle, ellipse, zoom, voltage]


def upcrossings(v, n, current, h, count):
    ve = eq_v(current)
    prev = v
    hits = []
    pts = []
    t = 0.0
    while len(hits) < count and t < 2000:
        v, n = rk4(v, n, current, h)
        t += abs(h)
        pts.append((v, n))
        if prev < ve <= v:
            hits.append(len(pts) - 1)
        prev = v
    if len(hits) < count:
        raise SystemExit("section did not return")
    return pts, hits


def bistable_lists():
    current = 90.0
    ve, ne = eq_v(current), ninf(eq_v(current))
    v, n = 0.0, 0.4
    for _ in range(int(round(400 / 0.02))):
        v, n = rk4(v, n, current, 0.02)
    outer_raw, outer_hits = upcrossings(v, n, current, 0.02, 2)
    outer = decimate(outer_raw[outer_hits[0] : outer_hits[1] + 1], 120)
    outer.append(outer[0])

    v, n = ve + 4.0, ne
    for _ in range(int(round(900 / 0.02))):
        v, n = rk4(v, n, current, -0.02)
    inner_raw, inner_hits = upcrossings(v, n, current, -0.02, 2)
    inner = decimate(inner_raw[inner_hits[0] : inner_hits[1] + 1], 80)
    inner.reverse()
    inner.append(inner[0])

    a, b, c, d = jacobian(ve, ne)
    print("author-check I=90 trace", "negative" if a + d < 0 else "NONNEGATIVE", file=sys.stderr)
    # A displacement off each orbit, one return, compared with the section gap.
    def gap(orbit, step):
        v0, n0 = orbit[0]
        w, z = v0, n0 + 0.004
        for _ in range(int(round(80 / abs(step)))):
            w, z = rk4(w, z, current, step)
        back, hits = upcrossings(w, z, current, step, 1)
        return abs(back[hits[0]][1] - n0)

    print(
        "author-check inner displacement grows"
        if gap(inner, 0.02) > 0.004
        else "author-check INNER DID NOT GROW",
        file=sys.stderr,
    )
    print(
        "author-check outer displacement shrinks"
        if gap(outer, 0.02) < 0.004
        else "author-check OUTER DID NOT SHRINK",
        file=sys.stderr,
    )
    return [
        null_curve(current, "v"),
        null_curve(current, "n"),
        [(xm(v), ym(n)) for v, n in inner],
        [(xm(v), ym(n)) for v, n in outer],
    ]


def field_phi(v, n, current, phi):
    return (current - ionic(v, n)) / CM, phi * (ninf(v) - n) / tau(v)


def rk4_phi(v, n, current, phi, h):
    k1 = field_phi(v, n, current, phi)
    k2 = field_phi(v + 0.5 * h * k1[0], n + 0.5 * h * k1[1], current, phi)
    k3 = field_phi(v + 0.5 * h * k2[0], n + 0.5 * h * k2[1], current, phi)
    k4 = field_phi(v + h * k3[0], n + h * k3[1], current, phi)
    return (
        v + h * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]) / 6.0,
        n + h * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]) / 6.0,
    )


def arc_resample(pts, count, closed=False):
    dist = [0.0]
    for i in range(1, len(pts)):
        dx = pts[i][0] - pts[i - 1][0]
        dy = pts[i][1] - pts[i - 1][1]
        dist.append(dist[-1] + math.hypot(dx, dy))
    total = dist[-1]
    if total == 0:
        return [pts[0]] * count
    out = []
    j = 0
    for k in range(count):
        target = total * k / (count - 1)
        while j + 1 < len(dist) - 1 and dist[j + 1] < target:
            j += 1
        span = dist[j + 1] - dist[j]
        a = 0.0 if span == 0 else (target - dist[j]) / span
        x = pts[j][0] + a * (pts[j + 1][0] - pts[j][0])
        y = pts[j][1] + a * (pts[j + 1][1] - pts[j][1])
        out.append((x, y))
    if closed:
        out[-1] = out[0]
    return out


def relaxation_lists():
    current = 100.0
    vlo, vhi, nlo, nhi = -72.0, 56.0, 0.0, 0.58
    pw, ph = 5.4, 3.2
    tw, th = 4.6, 3.2
    tvlo, tvhi = -65.0, 55.0

    def rx(v):
        return (v - vlo) / (vhi - vlo) * pw

    def ry(n):
        return (n - nlo) / (nhi - nlo) * ph

    def tx(s):
        return s * tw

    def ty(v):
        return (v - tvlo) / (tvhi - tvlo) * th

    knees = critical_knees(current)
    left, right = knees
    n_lo, n_hi = n_of_v(left, current), n_of_v(right, current)

    def crit_seg(a, b):
        pts = []
        v = a
        while v < b - 1e-9:
            n = n_of_v(v, current)
            if nlo <= n <= nhi:
                pts.append((rx(v), ry(n)))
            v += 1.0
        nb = n_of_v(b, current)
        if nlo <= nb <= nhi:
            pts.append((rx(b), ry(nb)))
        return pts

    c_left = crit_seg(vlo, left)
    c_mid = crit_seg(left, right)
    c_right = crit_seg(right, vhi)

    orbits = []
    traces = []
    gaps_lo, gaps_hi = [], []
    phis = (0.04, 0.01, 0.0025)
    for phi in phis:
        h = 0.05
        t_trans = 24.0 / phi
        v, n = 0.0, 0.3
        for _ in range(int(round(t_trans / h))):
            v, n = rk4_phi(v, n, current, phi, h)
        raw = []
        crosses = []
        prev = v
        t = 0.0
        max_t = 12.0 / phi
        while len(crosses) < 2 and t < max_t:
            v, n = rk4_phi(v, n, current, phi, h)
            t += h
            raw.append((t, v, n))
            if prev < 0.0 <= v:
                crosses.append(len(raw) - 1)
            prev = v
        if len(crosses) < 2:
            raise SystemExit("relaxation cycle did not close")
        seg = raw[crosses[0] : crosses[1] + 1]
        period = seg[-1][0] - seg[0][0]
        n_min = min(p[2] for p in seg)
        n_max = max(p[2] for p in seg)
        gaps_lo.append(n_lo - n_min)
        gaps_hi.append(n_max - n_hi)
        orb_xy = [(rx(p[1]), ry(p[2])) for p in seg]
        orb_xy.append(orb_xy[0])
        orbits.append(arc_resample(orb_xy, 120, closed=True))

        # Shift phase so upward crossing V=0 sits at s = 0.2
        t0 = seg[0][0]
        shifted = []
        for p in seg[:-1]:
            s = ((p[0] - t0) / period + 0.2) % 1.0
            shifted.append((s, p[1]))
        shifted.sort(key=lambda q: q[0])
        shifted.append((1.0, shifted[0][1]))
        trc_xy = [(tx(s), ty(v_)) for s, v_ in shifted]
        traces.append(arc_resample(trc_xy, 120, closed=False))

    if not (gaps_lo[0] > gaps_lo[1] > gaps_lo[2] > 0 and gaps_hi[0] > gaps_hi[1] > gaps_hi[2] > 0):
        raise SystemExit("knee gaps did not decrease monotonically")
    r_lo = (gaps_lo[0] / gaps_lo[1], gaps_lo[1] / gaps_lo[2])
    r_hi = (gaps_hi[0] / gaps_hi[1], gaps_hi[1] / gaps_hi[2])
    if not (all(2.2 < r < 2.7 for r in r_lo) and all(2.2 < r < 2.7 for r in r_hi)):
        raise SystemExit(f"fold scaling ratio out of expected 4^(2/3) band: {r_lo}, {r_hi}")
    print("author-check relaxation knee gaps shrink monotonically near 4^(2/3)", file=sys.stderr)
    return [c_left, c_mid, c_right, *orbits, *traces]


def canard_lists():
    current = 85.0
    vlo, vhi, nlo, nhi = -65.0, 50.0, 0.0, 0.54
    pw, ph = 5.4, 3.2
    zvlo, zvhi, znlo, znhi = -56.0, 36.0, 0.04, 0.52
    zw, zh = 4.6, 3.2

    def lx(v):
        return (v - vlo) / (vhi - vlo) * pw

    def ly(n):
        return (n - nlo) / (nhi - nlo) * ph

    def zx(v):
        return (v - zvlo) / (zvhi - zvlo) * zw

    def zy(n):
        return (n - znlo) / (znhi - znlo) * zh

    knees = critical_knees(current)
    left, right = knees

    def crit_seg(a, b, xf, yf, xl, xh, nl, nh):
        pts = []
        v = max(a, xl)
        hi_v = min(b, xh)
        while v < hi_v - 1e-9:
            n = n_of_v(v, current)
            if nl <= n <= nh:
                pts.append((xf(v), yf(n)))
            v += 1.0
        nb = n_of_v(hi_v, current)
        if nl <= nb <= nh:
            end = (xf(hi_v), yf(nb))
            if not pts or math.hypot(pts[-1][0] - end[0], pts[-1][1] - end[1]) > 1e-9:
                pts.append(end)
        return pts

    c_left = crit_seg(vlo, left, lx, ly, vlo, vhi, nlo, nhi)
    c_mid = crit_seg(left, right, lx, ly, vlo, vhi, nlo, nhi)
    c_right = crit_seg(right, vhi, lx, ly, vlo, vhi, nlo, nhi)

    zc_left = crit_seg(zvlo, left, zx, zy, zvlo, zvhi, znlo, znhi)
    zc_mid = crit_seg(left, right, zx, zy, zvlo, zvhi, znlo, znhi)
    zc_right = crit_seg(right, zvhi, zx, zy, zvlo, zvhi, znlo, znhi)

    # Repelling slow manifold integrated backward from right fold
    v, n = right, n_of_v(right, current)
    sr_raw = [(v, n)]
    for _ in range(15000):
        v, n = rk4(v, n, current, -0.02)
        if v < vlo or n < nlo or n > nhi:
            break
        sr_raw.append((v, n))
    sr_raw.reverse()

    v60 = eq_v(60.0)
    n60 = ninf(v60)
    v85 = eq_v(current)
    n85 = ninf(v85)

    # Locate S_r at V = v60
    nsr = None
    for p1, p2 in zip(sr_raw, sr_raw[1:]):
        if (p1[0] - v60) * (p2[0] - v60) <= 0:
            t = (v60 - p1[0]) / (p2[0] - p1[0]) if p2[0] != p1[0] else 0.0
            nsr = p1[1] + t * (p2[1] - p1[1])
            break
    if nsr is None or not (n60 < nsr):
        raise SystemExit("rest at I=60 is not below repelling slow manifold")

    # Step trajectory from (v60, n60) at I = 85 for 140 ms
    h = 0.02
    v, n = v60, n60
    step_raw = [(v, n)]
    for _ in range(int(round(140.0 / h))):
        v, n = rk4(v, n, current, h)
        step_raw.append((v, n))
    if max(p[0] for p in step_raw) < 20.0:
        raise SystemExit("step 60->85 did not fire")

    # Ramp trajectory 60 -> 85 over 500 ms + 50 ms hold
    v, n = v60, n60
    ramp_raw = [(v, n)]
    steps_ramp = int(round(500.0 / h))
    for k in range(steps_ramp):
        icur = 60.0 + (current - 60.0) * (k * h / 500.0)
        v, n = rk4(v, n, icur, h)
        ramp_raw.append((v, n))
    for _ in range(int(round(50.0 / h))):
        v, n = rk4(v, n, current, h)
        ramp_raw.append((v, n))
    if max(p[0] for p in ramp_raw) > -10.0:
        raise SystemExit("500 ms ramp 60->85 fired unexpectedly")

    # Straddling trajectories +/- 1e-4 in n at V = v60
    def run_clipped(v_start, n_start, dur):
        vv, nn = v_start, n_start
        pts = [(vv, nn)]
        for _ in range(int(round(dur / h))):
            vv, nn = rk4(vv, nn, current, h)
            pts.append((vv, nn))
        return pts

    below_raw = run_clipped(v60, nsr - 1e-4, 150.0)
    above_raw = run_clipped(v60, nsr + 1e-4, 150.0)
    if max(p[0] for p in below_raw) < 20.0 or max(p[0] for p in above_raw) > -10.0:
        raise SystemExit("straddling trajectories failed to split")

    # Verify rest at I=85 is stable focus
    a, b, c, d = jacobian(v85, n85)
    tr, det = a + d, a * d - b * c
    if not (tr < 0 and tr * tr - 4 * det < 0):
        raise SystemExit("equilibrium at I=85 is not a stable focus")

    def in_zoom(raw, strict=False):
        pts = [(zx(p[0]), zy(p[1])) for p in raw if zvlo <= p[0] <= zvhi and znlo <= p[1] <= znhi]
        if strict and len(pts) != len(raw):
            raise SystemExit("straddling orbit left right-panel zoom box")
        return pts

    sr_left = arc_resample([(lx(p[0]), ly(p[1])) for p in sr_raw], 90)
    step_left = arc_resample([(lx(p[0]), ly(p[1])) for p in step_raw], 120)
    ramp_left = arc_resample([(lx(p[0]), ly(p[1])) for p in ramp_raw], 50)
    sr_zoom = arc_resample(in_zoom(sr_raw), 90)
    below_zoom = arc_resample(in_zoom(below_raw, strict=True), 120)
    above_zoom = arc_resample(in_zoom(above_raw, strict=True), 80)

    # Verify small-phi Hopf point approaches singular canard fold and stays subcritical (l1 > 0)
    lo_f, hi_f = 60.0, 110.0
    for _ in range(60):
        mid_f = 0.5 * (lo_f + hi_f)
        if eq_v(mid_f) < critical_knees(mid_f)[0]:
            lo_f = mid_f
        else:
            hi_f = mid_f
    i_fold = 0.5 * (lo_f + hi_f)

    def l1_hopf(v, n, cur, phi_val):
        hv, hn = 1e-3, 1e-4
        F = lambda dv, dn: field_phi(v + dv, n + dn, cur, phi_val)
        a = (F(hv, 0)[0] - F(-hv, 0)[0]) / (2 * hv)
        b = (F(0, hn)[0] - F(0, -hn)[0]) / (2 * hn)
        c = (F(hv, 0)[1] - F(-hv, 0)[1]) / (2 * hv)
        d = (F(0, hn)[1] - F(0, -hn)[1]) / (2 * hn)
        fxx = (F(hv, 0)[0] - 2 * F(0, 0)[0] + F(-hv, 0)[0]) / (hv * hv)
        fxy = (F(hv, hn)[0] - F(hv, -hn)[0] - F(-hv, hn)[0] + F(-hv, -hn)[0]) / (4 * hv * hn)
        fyy = (F(0, hn)[0] - 2 * F(0, 0)[0] + F(0, -hn)[0]) / (hn * hn)
        gxx = (F(hv, 0)[1] - 2 * F(0, 0)[1] + F(-hv, 0)[1]) / (hv * hv)
        gxy = (F(hv, hn)[1] - F(hv, -hn)[1] - F(-hv, hn)[1] + F(-hv, -hn)[1]) / (4 * hv * hn)
        gyy = (F(0, hn)[1] - 2 * F(0, 0)[1] + F(0, -hn)[1]) / (hn * hn)
        fxxx = (F(2 * hv, 0)[0] - 2 * F(hv, 0)[0] + 2 * F(-hv, 0)[0] - F(-2 * hv, 0)[0]) / (2 * hv**3)
        fxxy = (F(hv, hn)[0] - 2 * F(0, hn)[0] + F(-hv, hn)[0] - F(hv, -hn)[0] + 2 * F(0, -hn)[0] - F(-hv, -hn)[0]) / (2 * hv * hv * hn)
        fxyy = (F(hv, hn)[0] - 2 * F(hv, 0)[0] + F(hv, -hn)[0] - F(-hv, hn)[0] + 2 * F(-hv, 0)[0] - F(-hv, -hn)[0]) / (2 * hv * hn * hn)
        fyyy = (F(0, 2 * hn)[0] - 2 * F(0, hn)[0] + 2 * F(0, -hn)[0] - F(0, -2 * hn)[0]) / (2 * hn**3)
        gxxx = (F(2 * hv, 0)[1] - 2 * F(hv, 0)[1] + 2 * F(-hv, 0)[1] - F(-2 * hv, 0)[1]) / (2 * hv**3)
        gxxy = (F(hv, hn)[1] - 2 * F(0, hn)[1] + F(-hv, hn)[1] - F(hv, -hn)[1] + 2 * F(0, -hn)[1] - F(-hv, -hn)[1]) / (2 * hv * hv * hn)
        gxyy = (F(hv, hn)[1] - 2 * F(hv, 0)[1] + F(hv, -hn)[1] - F(-hv, hn)[1] + 2 * F(-hv, 0)[1] - F(-hv, -hn)[1]) / (2 * hv * hn * hn)
        gyyy = (F(0, 2 * hn)[1] - 2 * F(0, hn)[1] + 2 * F(0, -hn)[1] - F(0, -2 * hn)[1]) / (2 * hn**3)
        w = math.sqrt(a * d - b * c)
        q = (complex(b, 0), complex(-a, w))
        p = (complex(c, 0), complex(-a, -w))
        ip = p[0].conjugate() * q[0] + p[1].conjugate() * q[1]
        p = (p[0] / ip.conjugate(), p[1] / ip.conjugate())
        qb = (q[0].conjugate(), q[1].conjugate())
        B = lambda u, v_: (
            fxx * u[0] * v_[0] + fxy * (u[0] * v_[1] + u[1] * v_[0]) + fyy * u[1] * v_[1],
            gxx * u[0] * v_[0] + gxy * (u[0] * v_[1] + u[1] * v_[0]) + gyy * u[1] * v_[1],
        )
        C = lambda u, v_, z: (
            fxxx * u[0] * v_[0] * z[0] + fxxy * (u[0] * v_[0] * z[1] + u[0] * v_[1] * z[0] + u[1] * v_[0] * z[0]) + fxyy * (u[0] * v_[1] * z[1] + u[1] * v_[0] * z[1] + u[1] * v_[1] * z[0]) + fyyy * u[1] * v_[1] * z[1],
            gxxx * u[0] * v_[0] * z[0] + gxxy * (u[0] * v_[0] * z[1] + u[0] * v_[1] * z[0] + u[1] * v_[0] * z[0]) + gxyy * (u[0] * v_[1] * z[1] + u[1] * v_[0] * z[1] + u[1] * v_[1] * z[0]) + gyyy * u[1] * v_[1] * z[1],
        )
        solve2 = lambda m00, m01, m10, m11, r: ((m11 * r[0] - m01 * r[1]) / (m00 * m11 - m01 * m10), (-m10 * r[0] + m00 * r[1]) / (m00 * m11 - m01 * m10))
        u0 = solve2(-a, -b, -c, -d, B(q, qb))
        u2 = solve2(2j * w - a, -b, -c, 2j * w - d, B(q, q))
        term = (C(q, q, qb)[0] + 2 * B(q, u0)[0] + B(qb, u2)[0], C(q, q, qb)[1] + 2 * B(q, u0)[1] + B(qb, u2)[1])
        return (p[0].conjugate() * term[0] + p[1].conjugate() * term[1]).real / (2 * w)

    hopf_gaps = []
    for phi_test in (0.04, 0.01, 0.002):
        lo_h, hi_h = i_fold, 105.0
        for _ in range(60):
            mid_h = 0.5 * (lo_h + hi_h)
            ve_h = eq_v(mid_h)
            ne_h = ninf(ve_h)
            tr_h = (
                (field_phi(ve_h + 1e-5, ne_h, mid_h, phi_test)[0] - field_phi(ve_h - 1e-5, ne_h, mid_h, phi_test)[0]) / 2e-5
                + (field_phi(ve_h, ne_h + 1e-5, mid_h, phi_test)[1] - field_phi(ve_h, ne_h - 1e-5, mid_h, phi_test)[1]) / 2e-5
            )
            if tr_h < 0:
                lo_h = mid_h
            else:
                hi_h = mid_h
        i_h = 0.5 * (lo_h + hi_h)
        ve_h = eq_v(i_h)
        if l1_hopf(ve_h, ninf(ve_h), i_h, phi_test) <= 0:
            raise SystemExit("small-phi Hopf point was not subcritical (l1 <= 0)")
        hopf_gaps.append(i_h - i_fold)
    if not (hopf_gaps[0] > hopf_gaps[1] > hopf_gaps[2] > 0):
        raise SystemExit("small-phi Hopf point did not converge to singular canard fold")

    print("author-check I=85 equilibrium is stable focus", file=sys.stderr)
    print("author-check step 60->85 starts below S_r and fires; 500 ms ramp arrives above S_r", file=sys.stderr)
    print("author-check straddling trajectories +/-1e-4 around S_r split across quasi-threshold", file=sys.stderr)
    print("author-check small-phi Hopf approaches singular canard fold monotonically and stays subcritical (l1 > 0)", file=sys.stderr)
    return [
        c_left,
        c_mid,
        c_right,
        sr_left,
        step_left,
        ramp_left,
        zc_left,
        zc_mid,
        zc_right,
        sr_zoom,
        below_zoom,
        above_zoom,
    ]


FIGS = {
    "orbit": ("fnip-0011.tree", orbit_lists),
    "nullclines": ("fnip-0017.tree", nullcline_lists),
    "foci": ("fnip-0037.tree", foci_lists),
    "spiral": ("fnip-0046.tree", spiral_lists),
    "cycle": ("fnip-0056.tree", cycle_lists),
    "equilibrium": ("fnip-0084.tree", equilibrium_lists),
    "bistable": ("fnip-0102.tree", bistable_lists),
    "critical": ("fnip-0167.tree", critical_lists),
    "relaxation": ("fnip-0182.tree", relaxation_lists),
    "canard": ("fnip-0189.tree", canard_lists),
}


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
        out.append(
            [
                (float(a), float(b))
                for a, b in re.findall(
                    r"\(([+-]?\d+\.\d+)\s*,\s*([+-]?\d+\.\d+)\)", body
                )
            ]
        )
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
