"""Voltage trace of one slow-potassium burst.

Book: Izhikevich, Fig. 9.4, p. 328, with the fast pair of Fig. 4.1a,
p. 90. Parameters: C = 1, g_L = 8, E_L = -80, g_Na = 20, E_Na = 60,
g_K = 9, E_K = -90, tau = 0.152 ms, g_M = 5, tau_M = 20 ms.
Applied current I = 5 for the periodic burst and I = 0 for rest.
The slow variable is n_M.

--fig trace (fnip-0122): one burst and the following quiet stretch.
Classical RK4, dt = 0.02 ms, from (V, n, n_M) = (-70, 0, 0).
The drawn window is t = 260 ms to 345 ms, relabeled 0 to 85,
sampled every 0.2 ms.

The prose does not print the decimals this script reports.
"""
import math
import sys

GK, TAU, GM = 9.0, 0.152, 5.0


def sig(V, half, slope):
    return 1.0 / (1.0 + math.exp(-(V + half) / slope))


def rhs(state, I):
    V, n, nM = state
    dV = (I - 8.0 * (V + 80.0) - 20.0 * sig(V, 20.0, 15.0) * (V - 60.0)
          - GK * n * (V + 90.0) - GM * nM * (V + 90.0))
    dn = (sig(V, 25.0, 5.0) - n) / TAU
    dnM = (sig(V, 20.0, 5.0) - nM) / 20.0
    return (dV, dn, dnM)


def add(a, b, s):
    return tuple(x + s * y for x, y in zip(a, b))


def rk4(state, I, dt):
    k1 = rhs(state, I)
    k2 = rhs(add(state, k1, 0.5 * dt), I)
    k3 = rhs(add(state, k2, 0.5 * dt), I)
    k4 = rhs(add(state, k3, dt), I)
    return tuple(x + (dt / 6.0) * (a + 2 * b + 2 * c + d)
                 for x, a, b, c, d in zip(state, k1, k2, k3, k4))


def run(I, dt, T, sample=None):
    state = (-70.0, 0.0, 0.0)
    t = 0.0
    prev = state[0]
    spikes = []
    samples = []
    vmin = vmax = nmin = nmax = None
    next_sample = 0.0 if sample else None
    while t <= T + 1e-9:
        if next_sample is not None and t + 1e-9 >= next_sample:
            samples.append((t, state[0], state[2]))
            next_sample += sample
        if t > 200.0:
            if vmin is None:
                vmin = vmax = state[0]
                nmin = nmax = state[2]
            vmin = min(vmin, state[0])
            vmax = max(vmax, state[0])
            nmin = min(nmin, state[2])
            nmax = max(nmax, state[2])
        if prev < -25.0 <= state[0]:
            spikes.append(t)
        prev = state[0]
        state = rk4(state, I, dt)
        t += dt
    return spikes, (vmin, vmax), (nmin, nmax), samples, state


def groups(spikes):
    out = []
    for s in spikes:
        if out and s - out[-1][-1] < 20.0:
            out[-1].append(s)
        else:
            out.append([s])
    return [g for g in out if g[0] > 200.0]


def report(label, dt):
    spikes, vr, nr, _, _ = run(5.0, dt, 400.0)
    late = groups(spikes)
    counts = [len(g) for g in late]
    periods = [round(b[0] - a[0], 2) for a, b in zip(late, late[1:])]
    print(label, "dt", dt, "counts", counts, "periods", periods,
          "V", tuple(round(x, 2) for x in vr),
          "nM", tuple(round(x, 4) for x in nr), file=sys.stderr)
    return late


def main():
    fig = "trace"
    if "--fig" in sys.argv:
        fig = sys.argv[sys.argv.index("--fig") + 1]
    if fig != "trace":
        raise SystemExit("unknown --fig " + fig)
    late = report("burst", 0.02)
    report("burst", 0.01)
    rest_spikes, _, _, _, rest_state = run(0.0, 0.02, 200.0)
    print("rest_spikes", len(rest_spikes),
          "rest_final", tuple(round(x, 4) for x in rest_state), file=sys.stderr)
    if not late:
        raise SystemExit("no burst after t=200")
    _, _, _, samples, _ = run(5.0, 0.02, 345.0, sample=0.2)
    window = [(t, V, nM) for t, V, nM in samples if 260.0 - 1e-8 <= t <= 345.0 + 1e-8]
    # rise through the spikes, fall through the quiet stretch
    active = [p for p in window if p[0] <= 273.0]
    silent = [p for p in window if p[0] >= 273.0]
    print("window_n", len(window),
          "nM_active", round(active[0][2], 4), round(max(p[2] for p in active), 4),
          "nM_silent_end", round(silent[-1][2], 4), file=sys.stderr)

    def x_of(t):
        return (t - 260.0) / 85.0 * 5.6

    def y_v(V):
        return (V + 80.0) / 90.0 * 2.4

    def y_n(nM):
        return nM / 0.08 * 1.6

    def coords(pairs):
        return " ".join("({:.3f},{:.3f})".format(x, y) for x, y in pairs)

    v_pts = coords((x_of(t), y_v(V)) for t, V, _ in window)
    n_pts = coords((x_of(t), y_n(nM)) for t, _, nM in window)
    lines = [
        r"\begin{tikzpicture}[line cap=round,font=\small]",
        r"  \useasboundingbox (-0.85,-0.55) rectangle (6.45,6.45);",
        r"\begin{scope}[yshift=3.55cm]",
        r"  \draw[->] (0,0) -- (6.05,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,2.55) node[above] {$V$};",
    ]
    for ms, lab in ((0, "0"), (40, "40"), (80, "80")):
        x = ms / 85.0 * 5.6
        lines.append(
            r"  \draw ({:.3f},0) -- ({:.3f},-0.05) node[below] {{${}$}};".format(x, x, lab))
    for V, lab in ((-80, "-80"), (-40, "-40"), (0, "0")):
        y = y_v(V)
        lines.append(
            r"  \draw (0,{:.3f}) -- (-0.05,{:.3f}) node[left] {{${}$}};".format(y, y, lab))
    lines.append(r"  \draw[thick] plot coordinates {{{}}};".format(v_pts))
    lines += [
        r"\end{scope}",
        r"\begin{scope}",
        r"  \draw[->] (0,0) -- (6.05,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,1.85) node[above] {$n_{M}$};",
    ]
    for ms, lab in ((0, "0"), (40, "40"), (80, "80")):
        x = ms / 85.0 * 5.6
        lines.append(
            r"  \draw ({:.3f},0) -- ({:.3f},-0.05) node[below] {{${}$}};".format(x, x, lab))
    for nM, lab in ((0.0, "0"), (0.04, "0.04"), (0.08, "0.08")):
        y = y_n(nM)
        lines.append(
            r"  \draw (0,{:.3f}) -- (-0.05,{:.3f}) node[left] {{${}$}};".format(y, y, lab))
    lines.append(r"  \draw[thick] plot coordinates {{{}}};".format(n_pts))
    lines.append(r"\end{scope}")
    lines.append(r"\end{tikzpicture}")
    sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
