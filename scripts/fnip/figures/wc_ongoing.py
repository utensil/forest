"""Computed figures for Wilson-Cowan ongoing dynamics
and partial-observability Kalman filtering (fnip-0200, fnip-0204).

Wilson-Cowan (1972) / Cowan-Neuman-van Drongelen (2016), eq. (7):
  tau * dE/dt = -E + (1 - r*E) * f_E(w_EE*E - w_EI*I + h_E(t))
  tau * dI/dt = -I + (1 - r*I) * f_I(w_IE*E - w_II*I + h_I(t))
with shifted logistic sigmoid f_k(x) = sig(a_k*(x - th_k)) - sig(-a_k*th_k)
so that f_k(0) = 0, matching Cowan et al. (2016, p. 10).

Usage:
  uv run --with numpy --with scipy python scripts/fnip/figures/wc_ongoing.py --check
  uv run --with numpy --with scipy python scripts/fnip/figures/wc_ongoing.py --fig ongoing
  uv run --with numpy --with scipy python scripts/fnip/figures/wc_ongoing.py --fig kalman
"""

import argparse
import math
import sys
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import root

# Bistable Wilson-Cowan parameters (Wilson & Cowan 1972 Fig. 6 family, Cowan et al. 2016 eq. (7))
WC_BI = dict(
    tau=10.0, r=1.0,
    wEE=12.0, wEI=4.0, wIE=13.0, wII=11.0,
    aE=1.2, thE=2.8, aI=1.0, thI=4.0,
    hE=0.0, hI=0.0,
)

# Oscillatory Wilson-Cowan parameters (Hopf limit cycle, Cowan et al. 2016 eq. (7))
WC_OSC = dict(
    tau=10.0, r=1.0,
    wEE=16.0, wEI=12.0, wIE=15.0, wII=3.0,
    aE=1.3, thE=4.0, aI=2.0, thI=3.7,
    hE=1.25, hI=0.0,
)

# Pulse protocol for identical stimulus splitting nearby states around the separatrix
PULSE_T0 = 15.0
PULSE_DT = 15.0
PULSE_AMP = 0.85


def sig(x):
    x = np.clip(x, -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-x))


def f_pop(x, a, th):
    return sig(a * (x - th)) - sig(-a * th)


def df_pop(x, a, th):
    s = sig(a * (x - th))
    return a * s * (1.0 - s)


def wc_rhs(t, y, p, hE_fn=None):
    E, I = y
    hE = p["hE"] if hE_fn is None else hE_fn(t)
    uE = p["wEE"] * E - p["wEI"] * I + hE
    uI = p["wIE"] * E - p["wII"] * I + p["hI"]
    dE = (-E + (1.0 - p["r"] * E) * f_pop(uE, p["aE"], p["thE"])) / p["tau"]
    dI = (-I + (1.0 - p["r"] * I) * f_pop(uI, p["aI"], p["thI"])) / p["tau"]
    return [dE, dI]


def wc_jac(E, I, p):
    uE = p["wEE"] * E - p["wEI"] * I + p["hE"]
    uI = p["wIE"] * E - p["wII"] * I + p["hI"]
    fE = f_pop(uE, p["aE"], p["thE"])
    dfE = df_pop(uE, p["aE"], p["thE"])
    fI = f_pop(uI, p["aI"], p["thI"])
    dfI = df_pop(uI, p["aI"], p["thI"])
    a = (-1.0 - p["r"] * fE + (1.0 - p["r"] * E) * p["wEE"] * dfE) / p["tau"]
    b = (-(1.0 - p["r"] * E) * p["wEI"] * dfE) / p["tau"]
    c = ((1.0 - p["r"] * I) * p["wIE"] * dfI) / p["tau"]
    d = (-1.0 - p["r"] * fI - (1.0 - p["r"] * I) * p["wII"] * dfI) / p["tau"]
    return np.array([[a, b], [c, d]], dtype=float)


def find_equilibria(p):
    found = []
    for e0 in np.linspace(0.0, 0.5, 11):
        for i0 in np.linspace(0.0, 0.5, 11):
            sol = root(lambda y: wc_rhs(0.0, y, p), [e0, i0], tol=1e-12)
            if sol.success and -0.02 <= sol.x[0] <= 0.65 and -0.02 <= sol.x[1] <= 0.65:
                if np.linalg.norm(wc_rhs(0.0, sol.x, p)) < 1e-10:
                    if not any(np.linalg.norm(sol.x - q) < 1e-4 for q in found):
                        found.append(sol.x)
    found.sort(key=lambda q: q[0])
    return found


def simulate_ongoing_ensemble():
    """Find bistable fixed points and run identical brief pulse on two nearby initial states."""
    eqs = find_equilibria(WC_BI)
    h_fn = lambda t: WC_BI["hE"] + (PULSE_AMP if PULSE_T0 <= t <= PULSE_T0 + PULSE_DT else 0.0)
    t_eval = np.linspace(0.0, 220.0, 441)
    # Initial states chosen straddling the threshold response to the identical pulse
    # Starting from the low equilibrium, also test nearby states (one slightly depressed, one slightly excited)
    low_eq = eqs[0]
    y_sub = [0.02, 0.01]
    y_sup = [0.08, 0.01]
    # Also run a small ring of 8 starting states around a pre-excited state near the separatrix
    sol_sub = solve_ivp(wc_rhs, (0.0, 220.0), y_sub, args=(WC_BI, h_fn), method="DOP853", rtol=1e-9, atol=1e-11, t_eval=t_eval, max_step=0.5)
    sol_sup = solve_ivp(wc_rhs, (0.0, 220.0), y_sup, args=(WC_BI, h_fn), method="DOP853", rtol=1e-9, atol=1e-11, t_eval=t_eval, max_step=0.5)
    return eqs, t_eval, sol_sub, sol_sup, h_fn


def simulate_kalman():
    """Continuous-discrete EKF on oscillatory WC circuit observing only y = E + noise."""
    p = WC_OSC
    # Start on limit cycle after transient
    sol_tr = solve_ivp(wc_rhs, (0.0, 400.0), [0.2, 0.1], args=(p,), method="DOP853", rtol=1e-9, atol=1e-11)
    y0_true = sol_tr.y[:, -1]

    dt = 0.5  # ms
    N = 400   # 200 ms
    ts = np.arange(N + 1) * dt
    rng = np.random.default_rng(42)

    # Integrate true nonlinear oscillator
    sol_true = solve_ivp(wc_rhs, (0.0, N * dt), y0_true, args=(p,), method="DOP853", rtol=1e-9, atol=1e-11, t_eval=ts)
    X_true = sol_true.y.T  # (N+1, 2)

    sigma_obs = 0.03
    Y_obs = X_true[:, 0] + rng.normal(0.0, sigma_obs, size=N + 1)

    C_mat = np.array([[1.0, 0.0]])
    Q = np.diag([1e-5, 1e-5])
    R = np.array([[sigma_obs ** 2]])

    # EKF initialized far from true state (both E and I wrong)
    x_hat = np.array([0.05, 0.35])
    P = np.diag([0.05, 0.05])
    X_hat = np.zeros_like(X_true)
    X_hat[0] = x_hat

    # Also test uncoupled (wEI=0) observability rank drop at midpoint equilibrium
    p_unc = dict(p, wEI=0.0)
    J_osc = wc_jac(X_true[0, 0], X_true[0, 1], p)
    J_unc = wc_jac(X_true[0, 0], X_true[0, 1], p_unc)
    O_osc = np.vstack([C_mat, C_mat @ J_osc])
    O_unc = np.vstack([C_mat, C_mat @ J_unc])

    # Run EKF
    for k in range(N):
        # Predict (RK4 step for state, linearized Euler/midpoint for covariance)
        def step(y):
            k1 = np.array(wc_rhs(0.0, y, p))
            k2 = np.array(wc_rhs(0.0, y + 0.5 * dt * k1, p))
            k3 = np.array(wc_rhs(0.0, y + 0.5 * dt * k2, p))
            k4 = np.array(wc_rhs(0.0, y + dt * k3, p))
            return y + (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)
        J = wc_jac(x_hat[0], x_hat[1], p)
        F = np.eye(2) + dt * J + 0.5 * (dt ** 2) * (J @ J)
        x_pred = step(x_hat)
        P_pred = F @ P @ F.T + Q
        # Update
        S = C_mat @ P_pred @ C_mat.T + R
        K = P_pred @ C_mat.T @ np.linalg.inv(S)
        x_hat = x_pred + (K @ (Y_obs[k + 1] - C_mat @ x_pred)).ravel()
        x_hat = np.clip(x_hat, 0.0, 1.0)
        P = (np.eye(2) - K @ C_mat) @ P_pred
        X_hat[k + 1] = x_hat

    # Also compute open-loop (no feedback correction) from same wrong initial state for comparison
    sol_open = solve_ivp(wc_rhs, (0.0, N * dt), [0.05, 0.35], args=(p,), method="DOP853", rtol=1e-9, atol=1e-11, t_eval=ts)
    return ts, X_true, Y_obs, X_hat, sol_open.y.T, O_osc, O_unc


def run_check():
    eqs, ts, sub, sup, _ = simulate_ongoing_ensemble()
    print(f"WC_BI equilibria ({len(eqs)}): {[np.round(e, 4).tolist() for e in eqs]}", file=sys.stderr)
    for i, e in enumerate(eqs):
        ev = np.linalg.eigvals(wc_jac(e[0], e[1], WC_BI))
        print(f"  eq[{i}] eigs={np.round(ev, 4).tolist()}", file=sys.stderr)
    assert len(eqs) == 3, f"expected 3 bistable equilibria, got {len(eqs)}"
    print(f"WC_BI final E: sub={sub.y[0, -1]:.4f}, sup={sup.y[0, -1]:.4f}", file=sys.stderr)
    assert abs(sub.y[0, -1] - eqs[0][0]) < 0.02, "sub did not return to low eq"
    assert abs(sup.y[0, -1] - eqs[2][0]) < 0.02, "sup did not jump to high eq"

    ts_k, Xt, Yo, Xh, Xo, O_osc, O_unc = simulate_kalman()
    err_i_init = abs(Xh[0, 1] - Xt[0, 1])
    err_i_tail = float(np.sqrt(np.mean((Xh[160:, 1] - Xt[160:, 1]) ** 2)))
    err_e_tail = float(np.sqrt(np.mean((Xh[160:, 0] - Xt[160:, 0]) ** 2)))
    print(f"WC_OSC true E range=[{Xt[:,0].min():.4f}, {Xt[:,0].max():.4f}], I range=[{Xt[:,1].min():.4f}, {Xt[:,1].max():.4f}]", file=sys.stderr)
    print(f"Observability rank: coupled={np.linalg.matrix_rank(O_osc)}, uncoupled(wEI=0)={np.linalg.matrix_rank(O_unc)}", file=sys.stderr)
    print(f"EKF hidden I init err={err_i_init:.4f}, tail RMSE={err_i_tail:.4f}, E tail RMSE={err_e_tail:.4f}", file=sys.stderr)
    assert np.linalg.matrix_rank(O_osc) == 2
    assert np.linalg.matrix_rank(O_unc) == 1
    assert err_i_tail < 0.03
    print("CHECK OK", file=sys.stderr)


def emit_ongoing_tikz():
    eqs, ts, sub, sup, _ = simulate_ongoing_ensemble()
    def tx(t): return t / 220.0 * 4.4
    def ey(e): return e / 0.55 * 2.7
    def px(e): return e / 0.55 * 3.8
    def py(i): return i / 0.45 * 2.7
    def c_pts(xs, ys, k=4):
        pts = list(zip(xs, ys))[::k]
        if pts[-1] != (xs[-1], ys[-1]): pts.append((xs[-1], ys[-1]))
        return " ".join(f"({x:.3f},{y:.3f})" for x, y in pts)

    # Approximate separatrix by bisection from E-grid along I=0..0.4
    sep_pts = []
    h0 = None
    for iv in np.linspace(0.0, 0.30, 19):
        lo, hi = 0.0, 0.45
        for _ in range(18):
            mid = 0.5 * (lo + hi)
            s = solve_ivp(wc_rhs, (0.0, 180.0), [mid, iv], args=(WC_BI,), method="RK45", rtol=1e-6, atol=1e-8)
            if s.y[0, -1] > eqs[1][0]: hi = mid
            else: lo = mid
        sep_pts.append((0.5 * (lo + hi), iv))

    lines = [
        r"\begin{tikzpicture}[line cap=round,line join=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.75,-0.55) rectangle (10.15,3.45);",
        # Left panel: phase plane (E, I)
        r"\begin{scope}",
        r"  \draw[->] (0,0) -- (4.05,0) node[right] {$E$};",
        r"  \draw[->] (0,0) -- (0,2.90) node[above] {$I$};",
        rf"  \draw ({px(0.2):.3f},0) -- ({px(0.2):.3f},-0.05) node[below] {{$0.2$}};",
        rf"  \draw ({px(0.4):.3f},0) -- ({px(0.4):.3f},-0.05) node[below] {{$0.4$}};",
        rf"  \draw (0,{py(0.2):.3f}) -- (-0.05,{py(0.2):.3f}) node[left] {{$0.2$}};",
        rf"  \draw (0,{py(0.4):.3f}) -- (-0.05,{py(0.4):.3f}) node[left] {{$0.4$}};",
        rf"  \draw[black!45,densely dashed] plot coordinates {{{c_pts([px(p[0]) for p in sep_pts], [py(p[1]) for p in sep_pts], k=1)}}};",
        rf"  \draw[thick,black!75,densely dotted] plot coordinates {{{c_pts([px(e) for e in sub.y[0]], [py(i) for i in sub.y[1]], k=4)}}};",
        rf"  \draw[thick] plot coordinates {{{c_pts([px(e) for e in sup.y[0]], [py(i) for i in sup.y[1]], k=4)}}};",
        rf"  \fill ({px(eqs[0][0]):.3f},{py(eqs[0][1]):.3f}) circle (1.5pt) node[below right] {{$E_{{\mathrm{{low}}}}$}};",
        rf"  \draw[fill=white,thick] ({px(eqs[1][0]):.3f},{py(eqs[1][1]):.3f}) circle (1.5pt);",
        rf"  \fill ({px(eqs[2][0]):.3f},{py(eqs[2][1]):.3f}) circle (1.5pt) node[above left] {{$E_{{\mathrm{{high}}}}$}};",
        r"  \node[above] at (1.9,2.80) {Phase plane $(E,I)$};",
        r"\end{scope}",
        # Right panel: E(t) with pulse bar
        r"\begin{scope}[xshift=5.15cm]",
        rf"  \fill[black!12] ({tx(PULSE_T0):.3f},0) rectangle ({tx(PULSE_T0+PULSE_DT):.3f},2.70);",
        r"  \draw[->] (0,0) -- (4.60,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,2.90) node[above] {$E$};",
        rf"  \draw ({tx(100):.3f},0) -- ({tx(100):.3f},-0.05) node[below] {{$100$}};",
        rf"  \draw ({tx(200):.3f},0) -- ({tx(200):.3f},-0.05) node[below] {{$200$}};",
        rf"  \draw (0,{ey(0.2):.3f}) -- (-0.05,{ey(0.2):.3f}) node[left] {{$0.2$}};",
        rf"  \draw (0,{ey(0.4):.3f}) -- (-0.05,{ey(0.4):.3f}) node[left] {{$0.4$}};",
        rf"  \draw[thick,black!75,densely dotted] plot coordinates {{{c_pts([tx(t) for t in ts], [ey(e) for e in sub.y[0]], k=4)}}};",
        rf"  \draw[thick] plot coordinates {{{c_pts([tx(t) for t in ts], [ey(e) for e in sup.y[0]], k=4)}}};",
        rf"  \node[above,font=\scriptsize] at ({tx(PULSE_T0+0.5*PULSE_DT):.3f},2.42) {{pulse}};",
        r"  \node[above] at (2.2,2.80) {Identical pulse, split outcomes};",
        r"\end{scope}",
        r"\end{tikzpicture}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


def emit_kalman_tikz():
    ts, Xt, Yo, Xh, Xo, _, _ = simulate_kalman()
    def tx(t): return t / 200.0 * 4.3
    def vy(v): return v / 0.55 * 2.5
    def c_pts(xs, ys, k=4):
        pts = list(zip(xs, ys))[::k]
        if pts[-1] != (xs[-1], ys[-1]): pts.append((xs[-1], ys[-1]))
        return " ".join(f"({x:.3f},{y:.3f})" for x, y in pts)

    lines = [
        r"\begin{tikzpicture}[line cap=round,line join=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.75,-0.55) rectangle (10.15,3.30);",
        # Left: observed E(t)
        r"\begin{scope}",
        r"  \draw[->] (0,0) -- (4.50,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,2.70) node[above] {$E$};",
        rf"  \draw ({tx(100):.3f},0) -- ({tx(100):.3f},-0.05) node[below] {{$100$}};",
        rf"  \draw ({tx(200):.3f},0) -- ({tx(200):.3f},-0.05) node[below] {{$200$}};",
        rf"  \draw (0,{vy(0.2):.3f}) -- (-0.05,{vy(0.2):.3f}) node[left] {{$0.2$}};",
        rf"  \draw (0,{vy(0.4):.3f}) -- (-0.05,{vy(0.4):.3f}) node[left] {{$0.4$}};",
        # Sparse measurement dots (explicit \fill lines for Forester parser safety)
        "\n".join(f"  \\fill[black!35] ({tx(ts[i]):.3f},{vy(max(0.0,min(0.55,Yo[i]))):.3f}) circle (0.7pt);" for i in range(0, len(ts), 8)),
        rf"  \draw[thick,black!75] plot coordinates {{{c_pts([tx(t) for t in ts], [vy(v) for v in Xt[:,0]], k=4)}}};",
        rf"  \draw[thick,densely dashed] plot coordinates {{{c_pts([tx(t) for t in ts], [vy(v) for v in Xh[:,0]], k=4)}}};",
        r"  \node[above] at (2.15,2.60) {Observed coordinate $E(t)$};",
        r"\end{scope}",
        # Right: hidden I(t)
        r"\begin{scope}[xshift=5.15cm]",
        r"  \draw[->] (0,0) -- (4.50,0) node[right] {$t$};",
        r"  \draw[->] (0,0) -- (0,2.70) node[above] {$I$};",
        rf"  \draw ({tx(100):.3f},0) -- ({tx(100):.3f},-0.05) node[below] {{$100$}};",
        rf"  \draw ({tx(200):.3f},0) -- ({tx(200):.3f},-0.05) node[below] {{$200$}};",
        rf"  \draw (0,{vy(0.2):.3f}) -- (-0.05,{vy(0.2):.3f}) node[left] {{$0.2$}};",
        rf"  \draw (0,{vy(0.4):.3f}) -- (-0.05,{vy(0.4):.3f}) node[left] {{$0.4$}};",
        rf"  \draw[thick,black!75] plot coordinates {{{c_pts([tx(t) for t in ts], [vy(v) for v in Xt[:,1]], k=4)}}};",
        rf"  \draw[thick,densely dashed] plot coordinates {{{c_pts([tx(t) for t in ts], [vy(v) for v in Xh[:,1]], k=4)}}};",
        rf"  \draw[black!45,densely dotted] plot coordinates {{{c_pts([tx(t) for t in ts], [vy(v) for v in Xo[:,1]], k=4)}}};",
        r"  \node[above] at (2.15,2.60) {Hidden coordinate $I(t)$};",
        r"\end{scope}",
        r"\end{tikzpicture}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--fig", choices=["ongoing", "kalman"])
    args = ap.parse_args()
    if args.check:
        run_check()
    if args.fig == "ongoing":
        emit_ongoing_tikz()
    elif args.fig == "kalman":
        emit_kalman_tikz()
    elif not args.check:
        ap.error("specify --check or --fig")


if __name__ == "__main__":
    main()
