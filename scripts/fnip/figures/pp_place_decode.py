#!/usr/bin/env python3
"""Reproducible numerics and static TikZ figure for FNIP Chapter 11
(point-process spike models, time-rescaling goodness-of-fit, Laplace-Gaussian
point-process filtering, and distinguished-limit linear Kalman recovery).

Usage:
  uv run --with numpy --with scipy python3 scripts/fnip/figures/pp_place_decode.py --check
  uv run --with numpy --with scipy python3 scripts/fnip/figures/pp_place_decode.py --fig place_decode
"""

import argparse
import math
import sys

import numpy as np
from scipy.stats import kstest, poisson


# ---------------------------------------------------------------------------
# Place-cell track benchmark parameters (Brown et al. 1998/2002 paradigm)
# ---------------------------------------------------------------------------

DT = 0.002          # 2 ms fine decoding step
T_TOTAL = 10.0      # 10 s track traversal
STEPS = int(round(T_TOTAL / DT))
STRIDE = 50         # 100 ms coarse bin width
DT_BIN = STRIDE * DT
N_BINS = STEPS // STRIDE

M_CELLS = 12
CENTERS = np.linspace(0.15, 1.85, M_CELLS)
SIGMA_PF = 0.22
R_MAX = 35.0
ALPHA_M = math.log(R_MAX)
Q_ACC = 12.0        # acceleration PSD for brisk track reversals


def track_pos(t):
    """Smooth back-and-forth trajectory on a 2.0 m linear track."""
    return 1.0 + 0.78 * np.sin(2.0 * np.pi * 0.45 * t - 0.35) + 0.12 * np.sin(2.0 * np.pi * 0.90 * t)


def log_lam_derivs(x):
    diff = x - CENTERS
    ll = ALPHA_M - 0.5 * (diff / SIGMA_PF) ** 2
    d1 = -diff / (SIGMA_PF ** 2)
    d2 = -np.ones(M_CELLS) / (SIGMA_PF ** 2)
    return ll, d1, d2


def simulate_ogata_spikes(pos_fn, t_end, seed):
    """Exact continuous-time Ogata thinning for M_CELLS Gaussian place cells."""
    rng = np.random.default_rng(seed)
    spike_times = []
    n_steps = int(round(t_end / DT))
    spikes_2ms = np.zeros((n_steps, M_CELLS), dtype=int)
    for m in range(M_CELLS):
        t_cur = 0.0
        st = []
        while True:
            t_cur += rng.exponential(1.0 / R_MAX)
            if t_cur >= t_end:
                break
            rate_m = math.exp(ALPHA_M - 0.5 * ((float(pos_fn(t_cur)) - CENTERS[m]) / SIGMA_PF) ** 2)
            if rng.random() < rate_m / R_MAX:
                st.append(t_cur)
                k_bin = int(t_cur / DT)
                if 0 <= k_bin < n_steps:
                    spikes_2ms[k_bin, m] += 1
        spike_times.append(np.array(st))
    return spike_times, spikes_2ms


def run_benchmark():
    """Run Ogata simulation, concatenated KS test, and strictly causal 3-decoder comparison."""
    t_end_grid = (np.arange(STEPS) + 1) * DT   # exact causal bin-end timestamps t_k^+ = (k+1)*DT
    x_true = track_pos(t_end_grid)

    spike_times, spikes_2ms = simulate_ogata_spikes(track_pos, T_TOTAL, seed=2026)

    # 1. Exact continuous-time concatenated Time-Rescaling KS test (tau_T^(m) + tau_1^(m+1) carry)
    dt_fine = 0.0005
    t_fine = np.arange(int(round(T_TOTAL / dt_fine)) + 1) * dt_fine
    x_fine = track_pos(t_fine)
    taus_true, taus_homog = [], []
    carry_t, carry_h = 0.0, 0.0
    for m in range(M_CELLS):
        lam_m = np.exp(ALPHA_M - 0.5 * ((x_fine - CENTERS[m]) / SIGMA_PF) ** 2)
        cum_l = np.concatenate([[0.0], np.cumsum(0.5 * (lam_m[:-1] + lam_m[1:]) * dt_fine)])
        lam_T = float(cum_l[-1])
        st = spike_times[m]
        mean_r = len(st) / T_TOTAL if len(st) > 0 else 1e-6
        if len(st) == 0:
            carry_t += lam_T
            carry_h += mean_r * T_TOTAL
            continue
        l_sp = np.interp(st, t_fine, cum_l)
        taus_true.append(carry_t + float(l_sp[0]))
        taus_true.extend(np.diff(l_sp).tolist())
        carry_t = lam_T - float(l_sp[-1])

        taus_homog.append(carry_h + mean_r * float(st[0]))
        taus_homog.extend((mean_r * np.diff(st)).tolist())
        carry_h = mean_r * (T_TOTAL - float(st[-1]))

    z_true = 1.0 - np.exp(-np.array(taus_true))
    z_homog = 1.0 - np.exp(-np.array(taus_homog))
    ks_t = kstest(z_true, "uniform")
    ks_h = kstest(z_homog, "uniform")
    ks_band95 = 1.36 / math.sqrt(len(z_true))

    # 2. Decoder (i): 2 ms spike-by-spike Laplace-Gaussian PPF
    a_pp = np.array([[1.0, DT], [0.0, 1.0]])
    q_pp = Q_ACC * np.array([[DT ** 3 / 3.0, DT ** 2 / 2.0], [DT ** 2 / 2.0, DT]])
    x_init = np.array([float(track_pos(0.0)) + 0.12, 0.0])
    p_init = np.diag([0.1, 1.0])

    x_pp = np.zeros((STEPS, 2))
    p_pp = np.zeros((STEPS, 2, 2))
    xc, pc = x_init.copy(), p_init.copy()
    min_eig_pp = float("inf")
    for k in range(STEPS):
        xp = a_pp @ xc
        pp = a_pp @ pc @ a_pp.T + q_pp
        ll, d1, d2 = log_lam_derivs(xp[0])
        lam = np.exp(ll)
        dn = spikes_2ms[k]
        p_inv = np.linalg.inv(pp)
        p_inv[0, 0] += float(np.sum((d1 ** 2) * lam * DT - (dn - lam * DT) * d2))
        eig_m = float(np.linalg.eigvalsh(p_inv).min())
        min_eig_pp = min(min_eig_pp, eig_m)
        assert eig_m > 0.0, f"PPF precision lost PD at step {k}"
        pc = np.linalg.inv(p_inv)
        xc = xp + pc[:, 0] * float(np.sum(d1 * (dn - lam * DT)))
        x_pp[k] = xc
        p_pp[k] = pc

    # 3. Decoder (ii): 100 ms binned nonlinear Laplace-Poisson EKF (strictly causal bin-end hold)
    y_bins = spikes_2ms[: N_BINS * STRIDE].reshape(N_BINS, STRIDE, M_CELLS).sum(axis=1)
    a_b = np.array([[1.0, DT_BIN], [0.0, 1.0]])
    q_b = Q_ACC * np.array([[DT_BIN ** 3 / 3.0, DT_BIN ** 2 / 2.0], [DT_BIN ** 2 / 2.0, DT_BIN]])

    x_bekf_bins = np.zeros((N_BINS, 2))
    xc, pc = x_init.copy(), p_init.copy()
    for b in range(N_BINS):
        xp = a_b @ xc
        pp = a_b @ pc @ a_b.T + q_b
        ll, d1, d2 = log_lam_derivs(xp[0])
        lam = np.exp(ll)
        dn = y_bins[b]
        p_inv = np.linalg.inv(pp)
        j_full = float(np.sum((d1 ** 2) * lam * DT_BIN - (dn - lam * DT_BIN) * d2))
        p_try = p_inv.copy()
        p_try[0, 0] += j_full
        if float(np.linalg.eigvalsh(p_try).min()) <= 1e-6:
            p_try = p_inv.copy()
            p_try[0, 0] += float(np.sum((d1 ** 2) * lam * DT_BIN))
        pc = np.linalg.inv(p_try)
        xc = xp + pc[:, 0] * float(np.sum(d1 * (dn - lam * DT_BIN)))
        x_bekf_bins[b] = xc

    # Strictly causal previous-completed-bin zero-order hold on t_k^+ = (k+1)*DT
    x_bekf_causal = np.zeros(STEPS)
    x_bekf_prop = np.zeros(STEPS)
    for k in range(STEPS):
        completed = (k + 1) // STRIDE - 1
        if completed < 0:
            x_bekf_causal[k] = x_init[0]
            x_bekf_prop[k] = x_init[0] + x_init[1] * ((k + 1) * DT)
        else:
            x_bekf_causal[k] = x_bekf_bins[completed, 0]
            dt_rem = (k + 1 - (completed + 1) * STRIDE) * DT
            x_bekf_prop[k] = x_bekf_bins[completed, 0] + x_bekf_bins[completed, 1] * dt_rem

    # 4. Decoder (iii): Out-of-sample 100 ms binned linear Kalman (trained on full integrated 100 ms counts)
    def train_pos(t):
        return 1.0 + 0.80 * np.cos(2.0 * np.pi * 0.37 * t + 0.6)

    _, spikes_tr_2ms = simulate_ogata_spikes(train_pos, T_TOTAL, seed=7777)
    y_tr = spikes_tr_2ms[: N_BINS * STRIDE].reshape(N_BINS, STRIDE, M_CELLS).sum(axis=1)
    x_tr_bin_end = train_pos((np.arange(N_BINS) + 1) * DT_BIN)
    x_des = np.column_stack([np.ones(N_BINS), x_tr_bin_end])
    beta_ols, _, _, _ = np.linalg.lstsq(x_des, y_tr, rcond=None)
    h0_kf = beta_ols[0]
    h_kf = np.zeros((M_CELLS, 2))
    h_kf[:, 0] = beta_ols[1]
    r_kf = np.cov((y_tr - x_des @ beta_ols).T) + 1e-4 * np.eye(M_CELLS)

    x_kf_bins = np.zeros((N_BINS, 2))
    xc, pc = x_init.copy(), p_init.copy()
    for b in range(N_BINS):
        xp = a_b @ xc
        pp = a_b @ pc @ a_b.T + q_b
        kg = pp @ h_kf.T @ np.linalg.inv(h_kf @ pp @ h_kf.T + r_kf)
        xc = xp + kg @ (y_bins[b] - h0_kf - h_kf @ xp)
        pc = (np.eye(2) - kg @ h_kf) @ pp
        x_kf_bins[b] = xc

    x_kf_causal = np.zeros(STEPS)
    for k in range(STEPS):
        completed = (k + 1) // STRIDE - 1
        x_kf_causal[k] = x_init[0] if completed < 0 else x_kf_bins[completed, 0]

    rmse_pp = float(np.sqrt(np.mean((x_pp[:, 0] - x_true) ** 2)))
    rmse_bekf_zoh = float(np.sqrt(np.mean((x_bekf_causal - x_true) ** 2)))
    rmse_bekf_prop = float(np.sqrt(np.mean((x_bekf_prop - x_true) ** 2)))
    rmse_kf_zoh = float(np.sqrt(np.mean((x_kf_causal - x_true) ** 2)))
    cov95 = float(np.mean(np.abs(x_pp[:, 0] - x_true) <= 1.96 * np.sqrt(p_pp[:, 0, 0])))

    return {
        "t": t_end_grid,
        "x_true": x_true,
        "x_pp": x_pp[:, 0],
        "sd_pp": np.sqrt(p_pp[:, 0, 0]),
        "x_bekf_zoh": x_bekf_causal,
        "x_kf_zoh": x_kf_causal,
        "z_true": np.sort(z_true),
        "z_homog": np.sort(z_homog),
        "ks_t": ks_t,
        "ks_h": ks_h,
        "ks_band95": ks_band95,
        "n_spikes": len(z_true),
        "min_eig_pp": min_eig_pp,
        "rmse_pp": rmse_pp,
        "rmse_bekf_zoh": rmse_bekf_zoh,
        "rmse_bekf_prop": rmse_bekf_prop,
        "rmse_kf_zoh": rmse_kf_zoh,
        "cov95": cov95,
    }


def check_kalman_recovery():
    """Verify exact Woodbury identity and O(mu_0^{-1/2}) convergence of state & covariance to Kalman filter."""
    rng = np.random.default_rng(12345)
    # 1. Exact Woodbury algebraic equivalence
    p_pred = np.array([[0.4, 0.1], [0.1, 0.3]])
    h_mat = rng.normal(size=(6, 2))
    r_mat = np.diag(rng.uniform(0.05, 0.5, size=6))
    innov = rng.normal(size=6)
    p_info = np.linalg.inv(np.linalg.inv(p_pred) + h_mat.T @ np.linalg.inv(r_mat) @ h_mat)
    dx_info = p_info @ h_mat.T @ np.linalg.inv(r_mat) @ innov
    kg = p_pred @ h_mat.T @ np.linalg.inv(h_mat @ p_pred @ h_mat.T + r_mat)
    p_kf = (np.eye(2) - kg @ h_mat) @ p_pred
    dx_kf = kg @ innov
    assert float(np.max(np.abs(p_info - p_kf))) < 1e-14
    assert float(np.max(np.abs(dx_info - dx_kf))) < 1e-14

    # 2. Distinguished limit mu_0 -> inf, alpha_m = h_m / sqrt(mu_0)
    n_steps = 200
    a_c = np.array([[0.96, 0.05], [-0.05, 0.96]])
    q_c = 0.02 * np.eye(2)
    x_lat = np.zeros((n_steps, 2))
    for k in range(1, n_steps):
        x_lat[k] = a_c @ x_lat[k - 1] + rng.multivariate_normal(np.zeros(2), q_c)

    h_tilde = np.array([[0.7, 0.2], [-0.6, 0.5], [0.1, -0.8], [-0.4, -0.4], [0.5, -0.3], [-0.2, 0.7]])
    m_c = h_tilde.shape[0]
    # Common-random-number quantile draws across mu0 for clean O(mu0^-1/2) comparison
    u_crn = rng.uniform(1e-9, 1.0 - 1e-9, size=(n_steps, m_c))
    errs = []
    for mu0 in (100.0, 1600.0, 6400.0):
        eps_k = 1.0 / math.sqrt(mu0)
        alpha_mat = h_tilde * eps_k
        lam_true = mu0 * np.exp(x_lat @ alpha_mat.T)
        counts = poisson.ppf(u_crn, lam_true)
        y_std = (counts - mu0) / math.sqrt(mu0)
        xh_p, ph_p = np.zeros(2), 0.5 * np.eye(2)
        xh_k, ph_k = np.zeros(2), 0.5 * np.eye(2)
        max_dx = 0.0
        max_dp = 0.0
        for k in range(n_steps):
            xp_p = a_c @ xh_p
            pp_p = a_c @ ph_p @ a_c.T + q_c
            lam_dt = mu0 * np.exp(alpha_mat @ xp_p)
            ph_p = np.linalg.inv(np.linalg.inv(pp_p) + alpha_mat.T @ np.diag(lam_dt) @ alpha_mat)
            xh_p = xp_p + ph_p @ alpha_mat.T @ (counts[k] - lam_dt)

            xp_k = a_c @ xh_k
            pp_k = a_c @ ph_k @ a_c.T + q_c
            kk = pp_k @ h_tilde.T @ np.linalg.inv(h_tilde @ pp_k @ h_tilde.T + np.eye(m_c))
            xh_k = xp_k + kk @ (y_std[k] - h_tilde @ xp_k)
            ph_k = (np.eye(2) - kk @ h_tilde) @ pp_k
            max_dx = max(max_dx, float(np.linalg.norm(xh_p - xh_k)))
            max_dp = max(max_dp, float(np.linalg.norm(ph_p - ph_k, ord="fro")))
        errs.append((mu0, eps_k, max_dx, max_dp))
    assert errs[2][2] < errs[1][2] < errs[0][2] and errs[2][2] < 2e-3
    assert errs[2][3] < errs[1][3] < errs[0][3] and errs[2][3] < 2e-3
    return errs


def run_check():
    res = run_benchmark()
    errs = check_kalman_recovery()
    assert res["ks_t"].statistic < res["ks_band95"]
    assert res["ks_h"].pvalue < 1e-20
    assert res["rmse_pp"] < res["rmse_bekf_zoh"] < res["rmse_kf_zoh"]
    assert res["min_eig_pp"] > 0.0
    print(f"Ogata spikes: {res['n_spikes']}; KS 95% band={res['ks_band95']:.4f}")
    print(f"  True place-field KS: D={res['ks_t'].statistic:.4f}, p={res['ks_t'].pvalue:.4f}")
    print(f"  Homogeneous null KS: D={res['ks_h'].statistic:.4f}, p={res['ks_h'].pvalue:.2e}")
    print(
        f"Causal 3-decoder RMSE: PPF(2ms)={res['rmse_pp']:.4f}m "
        f"(95%-CI={res['cov95']*100:.1f}%, min_eig={res['min_eig_pp']:.2f}) | "
        f"Binned-NL-EKF(100ms,ZOH)={res['rmse_bekf_zoh']:.4f}m (prop={res['rmse_bekf_prop']:.4f}m) | "
        f"OOS-Linear-KF(100ms,ZOH)={res['rmse_kf_zoh']:.4f}m"
    )
    print(
        "Kalman recovery O(mu0^-1/2) (mu0, max_dx, max_dP):",
        [(int(m), round(dx, 5), round(dp, 5)) for m, _e, dx, dp in errs],
    )
    print("pp_place_decode.py --check OK")


def emit_place_decode_tikz():
    res = run_benchmark()
    # Panel A (left): trajectory slice t in [0, 5] s (2.25 cycles)
    mask = res["t"] <= 5.0
    t_s = res["t"][mask]
    idx = np.linspace(0, len(t_s) - 1, 160, dtype=int)

    def px_a(t):
        return (t / 5.0) * 5.0

    def py_a(x):
        return (x / 2.0) * 2.6

    def pts_a(ts, xs):
        return " ".join(f"({px_a(t):.3f},{py_a(np.clip(x, 0.0, 2.0)):.3f})" for t, x in zip(ts, xs))

    upper = np.clip(res["x_pp"][mask][idx] + 1.96 * res["sd_pp"][mask][idx], 0.0, 2.0)
    lower = np.clip(res["x_pp"][mask][idx] - 1.96 * res["sd_pp"][mask][idx], 0.0, 2.0)
    band_pts = pts_a(t_s[idx], upper) + " " + pts_a(t_s[idx][::-1], lower[::-1])

    # Panel B (right): Concatenated Time-Rescaling KS plot
    n_k = len(res["z_true"])
    b_k = (np.arange(n_k) + 0.5) / n_k
    k_idx = np.linspace(0, n_k - 1, 90, dtype=int)

    def px_b(u):
        return u * 3.0

    def py_b(u):
        return u * 2.6

    def pts_b(us, vs):
        return " ".join(f"({px_b(u):.3f},{py_b(v):.3f})" for u, v in zip(us, vs))

    band = res["ks_band95"]
    lo_u = np.linspace(0.0, 1.0, 41)
    b_up = np.clip(lo_u + band, 0.0, 1.0)
    b_dn = np.clip(lo_u - band, 0.0, 1.0)

    lines = [
        r"\begin{tikzpicture}[line cap=round,line join=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.85,-0.98) rectangle (10.35,3.70);",
        r"  \begin{scope}[shift={(0,0)}]",
        r"    \node[font=\footnotesize\bfseries] at (2.50,3.38) {Causal decoding ($M = 12$ place cells)};",
        r"    \draw[->] (0,0) -- (5.20,0) node[right] {$t$ (s)};",
        r"    \draw[->] (0,0) -- (0,2.78) node[above] {$x$ (m)};",
        rf"    \draw ({px_a(1):.3f},0) -- ({px_a(1):.3f},-0.06) node[below] {{$1$}};",
        rf"    \draw ({px_a(2):.3f},0) -- ({px_a(2):.3f},-0.06) node[below] {{$2$}};",
        rf"    \draw ({px_a(3):.3f},0) -- ({px_a(3):.3f},-0.06) node[below] {{$3$}};",
        rf"    \draw ({px_a(4):.3f},0) -- ({px_a(4):.3f},-0.06) node[below] {{$4$}};",
        rf"    \draw ({px_a(5):.3f},0) -- ({px_a(5):.3f},-0.06) node[below] {{$5$}};",
        rf"    \draw (0,{py_a(1.0):.3f}) -- (-0.06,{py_a(1.0):.3f}) node[left] {{$1$}};",
        rf"    \draw (0,{py_a(2.0):.3f}) -- (-0.06,{py_a(2.0):.3f}) node[left] {{$2$}};",
        rf"    \fill[teal!22] plot coordinates {{{band_pts}}} -- cycle;",
        rf"    \draw[thick,black] plot coordinates {{{pts_a(t_s[idx], res['x_true'][mask][idx])}}};",
        rf"    \draw[thick,teal!75!black] plot coordinates {{{pts_a(t_s[idx], res['x_pp'][mask][idx])}}};",
        rf"    \draw[densely dashed,orange!85!black] plot coordinates {{{pts_a(t_s[idx], res['x_kf_zoh'][mask][idx])}}};",
        r"    \draw[thick,black] (-0.15,-0.74) -- (0.20,-0.74) node[right,font=\scriptsize,black] {true};",
        r"    \draw[thick,teal!75!black] (1.02,-0.74) -- (1.37,-0.74) node[right,font=\scriptsize,black] {$2$ ms PPF ($\pm 1.96\sigma$)};",
        r"    \draw[densely dashed,orange!85!black] (3.92,-0.74) -- (4.27,-0.74) node[right,font=\scriptsize,black] {$100$ ms KF};",
        r"  \end{scope}",
        r"  \begin{scope}[shift={(6.45,0)}]",
        r"    \node[font=\footnotesize\bfseries] at (1.50,3.38) {Time-rescaling KS test};",
        r"    \draw[->] (0,0) -- (3.20,0) node[right] {$b_{k}$};",
        r"    \draw[->] (0,0) -- (0,2.78) node[above] {$z_{(k)}$};",
        rf"    \draw ({px_b(0.5):.3f},0) -- ({px_b(0.5):.3f},-0.06) node[below] {{$0.5$}};",
        rf"    \draw ({px_b(1.0):.3f},0) -- ({px_b(1.0):.3f},-0.06) node[below] {{$1$}};",
        rf"    \draw (0,{py_b(0.5):.3f}) -- (-0.06,{py_b(0.5):.3f}) node[left] {{$0.5$}};",
        rf"    \draw (0,{py_b(1.0):.3f}) -- (-0.06,{py_b(1.0):.3f}) node[left] {{$1$}};",
        rf"    \draw[black!40,densely dotted] (0,0) -- ({px_b(1.0):.3f},{py_b(1.0):.3f});",
        rf"    \draw[black!45,dashed] plot coordinates {{{pts_b(lo_u, b_up)}}};",
        rf"    \draw[black!45,dashed] plot coordinates {{{pts_b(lo_u, b_dn)}}};",
        rf"    \draw[thick,teal!75!black] plot coordinates {{{pts_b(b_k[k_idx], res['z_true'][k_idx])}}};",
        rf"    \draw[thick,red!70!black] plot coordinates {{{pts_b(b_k[k_idx], res['z_homog'][k_idx])}}};",
        r"    \draw[thick,teal!75!black] (-0.08,-0.74) -- (0.27,-0.74) node[right,font=\scriptsize,black] {place-field};",
        r"    \draw[thick,red!70!black] (1.88,-0.74) -- (2.23,-0.74) node[right,font=\scriptsize,black] {homog.\ null};",
        r"  \end{scope}",
        r"\end{tikzpicture}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--fig", choices=["place_decode"])
    args = ap.parse_args()
    if args.check:
        run_check()
    if args.fig == "place_decode":
        emit_place_decode_tikz()
    if not (args.check or args.fig):
        ap.error("specify --check or --fig")


if __name__ == "__main__":
    main()
