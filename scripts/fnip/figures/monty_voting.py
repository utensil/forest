"""Minimal sensorimotor graph-memory and lateral-voting experiment
(FNIP Ch. 9, Volume Two pilot: tbp.monty).

Implements a 2D planar analogue of the evidence-based Learning Module
(Leadholm et al. 2025, arXiv:2507.04494, Sec. 3.2-3.5; Clay et al. 2024,
arXiv:2412.18354, Sec. 10.2) across four objects sharing an identical
[-1, 1]^2 body (12 flat-wall samples at s in {-0.7, 0, +0.7}, c=0)
with zero, one, or two high-curvature handle/knob features (c=1):

  0: Can  (0 knobs)
  1: Mug  (1 knob at (1.45, 0.0), normal +x)
  2: Jug  (2 near-corner knobs at (1.45, +0.50) normal +x and (+0.50, 1.45) normal +y)
  3: Pot  (2 wide-spaced knobs at (1.45, -0.50) normal +x and (-0.50, 1.45) normal +y)

Crucially, Jug and Pot carry the EXACT SAME multiset of local features and
outward surface normals (+x, c=1 and +y, c=1), differing strictly in relative
spatial displacement (1.34 vs. 2.76 in object coordinates).

Compares four inference regimes on a true Pot rotated by 90 deg CCW:
  1. Single LM (sequential walk of 4 observations, steps 0-3): ambiguous
     between Jug and Pot through step 2, isolating Pot at step 3 (8.0 vs 4.5).
  2. Three LMs with displacement-transformed lateral voting (1 step):
     uniquely isolates (Pot, R=90 deg) at 4.0 over Jug (2.0), Mug (0.0), Can (-1.0).
  3. Three LMs with rotation-only voting (matches object + rotation, omits spatial
     displacement): rules out Can (1.0) and Mug (3.0) yet ties (Jug, 90) and
     (Pot, 90) at 4.0, isolating the exact role of spatial displacement.
  4. Three LMs with bag-of-features voting (matches object only):
     ties Mug, Jug, and Pot at 4.0 across 5 object-pose pairs.

Usage:
  uv run --with numpy python scripts/fnip/figures/monty_voting.py --check
  uv run --with numpy python scripts/fnip/figures/monty_voting.py --fig voting
"""

import argparse
import sys
import numpy as np

OBJECTS = ["Can", "Mug", "Jug", "Pot"]
ANGLES_DEG = [0, 90, 180, 270]
EPS_SEARCH = 0.12
SIGMA_VOTE = 0.28
GAMMA_LOC = 1.5
GAMMA_VOTE = 1.0


def rot2(deg):
    a = np.deg2rad(deg)
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s], [s, c]])


def build_models():
    """Each model is a list of (location, outward_normal, curvature_feature)."""
    base = []
    for s in [-0.7, 0.0, 0.7]:
        base.append((np.array([1.0, s]), np.array([1.0, 0.0]), 0.0))
        base.append((np.array([-1.0, s]), np.array([-1.0, 0.0]), 0.0))
        base.append((np.array([s, 1.0]), np.array([0.0, 1.0]), 0.0))
        base.append((np.array([s, -1.0]), np.array([0.0, -1.0]), 0.0))
    return {
        "Can": list(base),
        "Mug": list(base) + [
            (np.array([1.45, 0.0]), np.array([1.0, 0.0]), 1.0),
        ],
        "Jug": list(base) + [
            (np.array([1.45, 0.50]), np.array([1.0, 0.0]), 1.0),
            (np.array([0.50, 1.45]), np.array([0.0, 1.0]), 1.0),
        ],
        "Pot": list(base) + [
            (np.array([1.45, -0.50]), np.array([1.0, 0.0]), 1.0),
            (np.array([-0.50, 1.45]), np.array([0.0, 1.0]), 1.0),
        ],
    }


def pose_and_feature_delta(obs_n, obs_c, mod_n, mod_c):
    """Leadholm et al. (2025) Eqs. (5)-(6):
    pose mismatch can be negative; non-pose feature match is non-negative."""
    pose_align = float(np.dot(obs_n, mod_n))
    de_r = 1.0 if pose_align > 0.95 else -1.5
    de_n = 1.0 if abs(obs_c - mod_c) < 0.25 else 0.0
    return de_r + de_n


def init_hypotheses(models, obs_n, obs_c):
    """Initialize one hypothesis per matching-normal model point and discrete rotation."""
    hyps = []
    for name in OBJECTS:
        for deg in ANGLES_DEG:
            R = rot2(deg)
            Rinv = R.T
            n_m = Rinv @ obs_n
            for x_i, n_i, c_i in models[name]:
                if np.dot(n_m, n_i) > 0.95:
                    de = pose_and_feature_delta(n_m, obs_c, n_i, c_i)
                    hyps.append({
                        "obj": name,
                        "deg": deg,
                        "R": R,
                        "x": x_i.copy(),
                        "e": de,
                    })
    return hyps


def step_evidence(hyps, models, disp_b, obs_n, obs_c, eps=EPS_SEARCH):
    """Displacement + local match update (Eqs. 4-6; empty-neighborhood penalty -GAMMA_LOC)."""
    for h in hyps:
        Rinv = h["R"].T
        h["x"] = h["x"] + Rinv @ disp_b
        n_m = Rinv @ obs_n
        pts = models[h["obj"]]
        best = -2.0
        found = False
        for x_i, n_i, c_i in pts:
            if np.linalg.norm(x_i - h["x"]) < eps:
                found = True
                de = pose_and_feature_delta(n_m, obs_c, n_i, c_i)
                if de > best:
                    best = de
        h["e"] += best if found else -GAMMA_LOC


def normalize_evidences(hyps):
    es = np.array([h["e"] for h in hyps], dtype=float)
    lo, hi = float(es.min()), float(es.max())
    if hi - lo < 1e-9:
        return np.zeros_like(es)
    return 2.0 * (es - lo) / (hi - lo) - 1.0


def apply_votes(lm_hyps, lm_pos, all_hyps, all_pos, sender_idx, mode="displaced", eps=EPS_SEARCH):
    """Leadholm et al. (2025) Sec. 3.5 lateral voting from sender_idx to lm_hyps.

    Modes:
      - 'displaced':       match (obj, deg) AND spatial proximity ||x_hat - x|| < eps
      - 'rotation_only':   match (obj, deg) ONLY (omit spatial displacement)
      - 'bag_of_features': match obj ONLY (omit displacement and rotation)
    """
    out = [dict(h, x=h["x"].copy()) for h in lm_hyps]
    src = all_hyps[sender_idx]
    norm_e = normalize_evidences(src)
    d_b = lm_pos - all_pos[sender_idx]
    for h in out:
        if mode == "displaced":
            best_w = 0.0
            best_v = 0.0
            for j, sh in enumerate(src):
                if sh["obj"] != h["obj"] or sh["deg"] != h["deg"]:
                    continue
                x_hat = sh["x"] + sh["R"].T @ d_b
                dist = float(np.linalg.norm(x_hat - h["x"]))
                if dist < eps:
                    w = float(np.exp(-0.5 * (dist / SIGMA_VOTE) ** 2))
                    if w > best_w:
                        best_w = w
                        best_v = norm_e[j]
            h["e"] += best_v * best_w if best_w > 0.0 else -GAMMA_VOTE
        elif mode == "rotation_only":
            matching = [norm_e[j] for j, sh in enumerate(src) if sh["obj"] == h["obj"] and sh["deg"] == h["deg"]]
            h["e"] += max(matching) if matching else -GAMMA_VOTE
        elif mode == "bag_of_features":
            matching = [norm_e[j] for j, sh in enumerate(src) if sh["obj"] == h["obj"]]
            h["e"] += max(matching) if matching else -GAMMA_VOTE
        else:
            raise ValueError(f"Unknown voting mode: {mode}")
    return out


def object_scores(hyps):
    scores = {name: -1e9 for name in OBJECTS}
    for h in hyps:
        if h["e"] > scores[h["obj"]]:
            scores[h["obj"]] = h["e"]
    return scores


def best_hyp(hyps):
    return max(hyps, key=lambda h: h["e"])


def observe(models, obj_name, deg, local_pt):
    R = rot2(deg)
    for x_i, n_i, c_i in models[obj_name]:
        if np.linalg.norm(x_i - np.array(local_pt)) < 1e-6:
            return R @ x_i, R @ n_i, c_i
    raise ValueError(f"Point {local_pt} not found in {obj_name}")


def run_experiment(eps=EPS_SEARCH):
    models = build_models()
    true_obj, true_deg = "Pot", 90
    # 3 body-frame sensor patches on rotated Pot (90 deg CCW):
    #   +x knob (1.45, -0.50) -> (+0.50, +1.45), normal (0, +1), c=1
    #   +y knob (-0.50, 1.45) -> (-1.45, -0.50), normal (-1, 0), c=1
    #   -y flat (0.0,  -1.0)  -> (+1.00,  0.00), normal (+1, 0), c=0
    p1 = observe(models, true_obj, true_deg, [1.45, -0.50])  # knob 1
    p2 = observe(models, true_obj, true_deg, [-0.50, 1.45])  # knob 2
    p3 = observe(models, true_obj, true_deg, [0.0, -1.0])    # flat back wall

    # 1. Single LM sequential walk: flat wall -> flat wall -> knob 1 -> knob 2
    w_pts = [
        observe(models, true_obj, true_deg, [0.0, -1.0]),
        observe(models, true_obj, true_deg, [0.7, -1.0]),
        observe(models, true_obj, true_deg, [1.45, -0.50]),
        observe(models, true_obj, true_deg, [-0.50, 1.45]),
    ]
    h_seq = init_hypotheses(models, w_pts[0][1], w_pts[0][2])
    seq_history = [object_scores(h_seq)]
    for t in range(1, len(w_pts)):
        disp = w_pts[t][0] - w_pts[t - 1][0]
        step_evidence(h_seq, models, disp, w_pts[t][1], w_pts[t][2], eps=eps)
        seq_history.append(object_scores(h_seq))

    # 2. Three LMs at t=0 simultaneously observing p1, p2, p3
    lms_init = [init_hypotheses(models, p[1], p[2]) for p in (p1, p2, p3)]
    lm_pos = [p[0] for p in (p1, p2, p3)]
    lm1_pre = object_scores(lms_init[0])

    # 2a. Full displacement-transformed lateral voting (into LM 0 from LM 1 and LM 2)
    h_vote = apply_votes(lms_init[0], lm_pos[0], lms_init, lm_pos, 1, mode="displaced", eps=eps)
    h_vote = apply_votes(h_vote, lm_pos[0], lms_init, lm_pos, 2, mode="displaced", eps=eps)
    scores_vote = object_scores(h_vote)
    top_vote = best_hyp(h_vote)

    # 2b. Rotation-only voting ablation (matches object + rotation, omits spatial displacement)
    h_rot = apply_votes(lms_init[0], lm_pos[0], lms_init, lm_pos, 1, mode="rotation_only", eps=eps)
    h_rot = apply_votes(h_rot, lm_pos[0], lms_init, lm_pos, 2, mode="rotation_only", eps=eps)
    scores_rot = object_scores(h_rot)

    # 2c. Bag-of-features voting ablation (matches object only)
    h_bof = apply_votes(lms_init[0], lm_pos[0], lms_init, lm_pos, 1, mode="bag_of_features", eps=eps)
    h_bof = apply_votes(h_bof, lm_pos[0], lms_init, lm_pos, 2, mode="bag_of_features", eps=eps)
    scores_bof = object_scores(h_bof)

    return {
        "true": (true_obj, true_deg),
        "p": (p1, p2, p3),
        "seq_history": seq_history,
        "lm1_pre": lm1_pre,
        "scores_vote": scores_vote,
        "top_vote": top_vote,
        "vote_hyps": h_vote,
        "scores_rot": scores_rot,
        "rot_hyps": h_rot,
        "scores_bof": scores_bof,
        "bof_hyps": h_bof,
    }


def check():
    res = run_experiment()
    sv = res["scores_vote"]
    sr = res["scores_rot"]
    sb = res["scores_bof"]
    tv = res["top_vote"]
    sh = res["seq_history"]
    print("True:", res["true"])
    print("LM0 pre-vote:", {k: round(v, 2) for k, v in res["lm1_pre"].items()})
    print("Single-LM walk:")
    for t, sc in enumerate(sh):
        print(f"  step {t}:", {k: round(v, 2) for k, v in sc.items()})
    print("3-LM displaced voting:    ", {k: round(v, 2) for k, v in sv.items()}, "top:", (tv["obj"], tv["deg"]))
    print("3-LM rotation-only voting:", {k: round(v, 2) for k, v in sr.items()})
    print("3-LM bag-of-features:     ", {k: round(v, 2) for k, v in sb.items()})

    # Pre-vote tie
    assert res["lm1_pre"]["Mug"] == res["lm1_pre"]["Jug"] == res["lm1_pre"]["Pot"], "Pre-vote must be 3-way tied"
    # Displaced voting uniquely isolates (Pot, 90)
    assert sv["Pot"] > sv["Jug"] + 1.5, "Displaced voting must isolate Pot over Jug"
    assert sv["Pot"] > sv["Mug"] + 3.5, "Displaced voting must isolate Pot over Mug"
    assert (tv["obj"], tv["deg"]) == ("Pot", 90), f"Wrong top pose: {tv['obj']}, {tv['deg']}"
    top_e = max(h["e"] for h in res["vote_hyps"])
    winners = [(h["obj"], h["deg"]) for h in res["vote_hyps"] if abs(h["e"] - top_e) < 1e-9]
    assert winners == [("Pot", 90)], f"Expected unique winner (Pot, 90), got {winners}"

    # Rotation-only ablation (omitting spatial displacement) must tie (Jug, 90) and (Pot, 90)
    rot_top_e = max(h["e"] for h in res["rot_hyps"])
    rot_winners = sorted(set((h["obj"], h["deg"]) for h in res["rot_hyps"] if abs(h["e"] - rot_top_e) < 1e-9))
    print("Rotation-only tied winners:", rot_winners)
    assert rot_winners == [("Jug", 90), ("Pot", 90)], f"Expected exact (Jug,90)/(Pot,90) tie, got {rot_winners}"

    # Bag-of-features ablation must tie Mug, Jug, and Pot across 5 poses
    bof_top_e = max(h["e"] for h in res["bof_hyps"])
    bof_winners = sorted(set((h["obj"], h["deg"]) for h in res["bof_hyps"] if abs(h["e"] - bof_top_e) < 1e-9))
    print("Bag-of-features tied winners:", bof_winners)
    assert len(bof_winners) == 5

    # Perturbation stability around EPS_SEARCH (both +-1e-3 and +-0.04)
    for delta in (-0.04, -1e-3, 1e-3, 0.04):
        rp = run_experiment(eps=EPS_SEARCH + delta)
        assert rp["scores_vote"] == sv, f"Displaced scores sensitive to eps+{delta}: {rp['scores_vote']} vs {sv}"
        assert rp["seq_history"] == sh, f"Walk history sensitive to eps+{delta}"
    print("CHECK OK (including EPS_SEARCH perturbation stability +-0.04)")


def emit_tikz():
    res = run_experiment()
    sv = res["scores_vote"]
    sr = res["scores_rot"]
    sb = res["scores_bof"]
    lines = [
        r"\begin{tikzpicture}[x=1cm,y=1cm,font=\sffamily\footnotesize,>=Latex]",
        r"% Left panel: rotated Pot (90 deg CCW) with 3 sensors, displacement arrows, and Jug ghost knobs",
        r"\begin{scope}[shift={(0,0)}]",
        r"  \node[font=\sffamily\footnotesize\bfseries] at (0,2.25) {True object: Pot ($R=90^\circ$)};",
        r"  \draw[gray!60,line width=0.9pt,fill=gray!8] (-1,-1) rectangle (1,1);",
        r"  % Competing Jug knob positions (identical normals, near-corner spacing)",
        r"  \draw[gray!55,densely dashed,line width=0.7pt] (-0.50,1.0) -- (-0.50,1.45);",
        r"  \draw[gray!55,densely dashed,fill=white,line width=0.7pt] (-0.50,1.45) circle (2.6pt);",
        r"  \draw[gray!55,densely dashed,line width=0.7pt] (-1.0,0.50) -- (-1.45,0.50);",
        r"  \draw[gray!55,densely dashed,fill=white,line width=0.7pt] (-1.45,0.50) circle (2.6pt);",
        r"  \node[font=\sffamily\tiny,gray!70!black] at (-1.18,1.58) {Jug knobs};",
        r"  % True Pot wide-spaced knobs at (+0.50, +1.45) and (-1.45, -0.50)",
        r"  \draw[teal!70!black,line width=0.8pt] (0.50,1.0) -- (0.50,1.45);",
        r"  \fill[teal!70!black] (0.50,1.45) circle (3.2pt);",
        r"  \draw[teal!70!black,line width=0.8pt] (-1.0,-0.50) -- (-1.45,-0.50);",
        r"  \fill[teal!70!black] (-1.45,-0.50) circle (3.2pt);",
        r"  % Sensor patches SM1, SM2, SM3",
        r"  \fill[orange!85!black] (0.50,1.45) circle (2.2pt) node[above=4pt] {$\mathrm{SM}_1$};",
        r"  \fill[violet!80!black] (-1.45,-0.50) circle (2.2pt) node[left=4pt] {$\mathrm{SM}_2$};",
        r"  \fill[blue!70!black] (1.0,0.0) circle (2.2pt) node[right=4pt] {$\mathrm{SM}_3$};",
        r"  % Body-frame displacement vectors",
        r"  \draw[->,violet!80!black,dashed,line width=0.8pt] (-1.38,-0.43) -- (0.43,1.38) node[midway,above left=4pt,fill=white,inner sep=1pt] {${}^B d_{2\to 1}$};",
        r"  \draw[->,blue!70!black,dashed,line width=0.8pt] (0.97,0.08) -- (0.53,1.37) node[midway,right=3pt,fill=white,inner sep=1pt] {${}^B d_{3\to 1}$};",
        r"\end{scope}",
        r"% Right panel: Object max-evidence comparison (displaced vs rotation-only vs bag-of-features)",
        r"\begin{scope}[shift={(3.75,-1.15)}]",
        r"  \node[font=\sffamily\footnotesize\bfseries] at (2.65,3.55) {Max evidence after 1 voting step};",
    ]
    y0 = 0.50
    scale = 0.50
    def y_of(v): return y0 + v * scale
    lines += [
        rf"  \draw[->] (0,{y0:.2f}) -- (5.25,{y0:.2f}) node[right] {{object}};",
        r"  \draw[->] (0,-0.15) -- (0,2.85) node[above] {$e$};",
    ]
    for tick in [-1.0, 0.0, 2.0, 4.0]:
        yt = y_of(tick)
        if tick != 0.0:
            lines.append(rf"  \draw[gray!35,dashed] (0,{yt:.2f}) -- (5.10,{yt:.2f});")
        lines.append(rf"  \node[left,font=\sffamily\scriptsize] at (0,{yt:.2f}) {{${tick:.1f}$}};")

    xs = [0.70, 1.95, 3.20, 4.45]
    bw = 0.18
    gap = 0.04
    for xc, name in zip(xs, OBJECTS):
        vd, vr, vb = sv[name], sr[name], sb[name]
        x1l, x1r = xc - 1.5 * bw - gap, xc - 0.5 * bw - gap
        x2l, x2r = xc - 0.5 * bw, xc + 0.5 * bw
        x3l, x3r = xc + 0.5 * bw + gap, xc + 1.5 * bw + gap
        c1 = "red!65!black!75" if vd < 0 else "teal!70!black"
        # Draw bars anchored strictly at y0 (e=0)
        if abs(vd) > 1e-6:
            lines.append(rf"  \fill[{c1}] ({x1l:.2f},{y0:.2f}) rectangle ({x1r:.2f},{y_of(vd):.2f});")
        else:
            lines.append(rf"  \draw[teal!70!black,line width=1.1pt] ({x1l:.2f},{y0:.2f}) -- ({x1r:.2f},{y0:.2f});")
        lines.append(rf"  \fill[violet!70!black!75] ({x2l:.2f},{y0:.2f}) rectangle ({x2r:.2f},{y_of(vr):.2f});")
        lines.append(rf"  \fill[orange!80!black!70] ({x3l:.2f},{y0:.2f}) rectangle ({x3r:.2f},{y_of(vb):.2f});")
        lines.append(rf"  \node[below] at ({xc:.2f},-0.22) {{{name}}};")
        # Clean non-overlapping numeric labels
        if name == "Can":
            lines.append(rf"  \node[below,font=\sffamily\tiny,red!65!black] at ({0.5*(x1l+x1r):.2f},{y_of(vd):.2f}) {{$-1$}};")
            lines.append(rf"  \node[above,font=\sffamily\tiny,black!75] at ({0.5*(x2l+x3r):.2f},{y_of(vr):.2f}) {{$1,1$}};")
        elif name == "Mug":
            lines.append(rf"  \node[above,font=\sffamily\tiny,teal!60!black] at ({0.5*(x1l+x1r):.2f},{y0:.2f}) {{$0$}};")
            lines.append(rf"  \node[above,font=\sffamily\tiny,violet!70!black] at ({0.5*(x2l+x2r):.2f},{y_of(vr):.2f}) {{$3$}};")
            lines.append(rf"  \node[above,font=\sffamily\tiny,orange!70!black] at ({0.5*(x3l+x3r):.2f},{y_of(vb):.2f}) {{$4$}};")
        elif name == "Jug":
            lines.append(rf"  \node[above,font=\sffamily\tiny,teal!60!black] at ({0.5*(x1l+x1r):.2f},{y_of(vd):.2f}) {{$2$}};")
            lines.append(rf"  \node[above,font=\sffamily\tiny,black!75] at ({0.5*(x2l+x3r):.2f},{y_of(vr):.2f}) {{$4,4$}};")
        elif name == "Pot":
            lines.append(rf"  \node[above,font=\sffamily\tiny,teal!60!black] at ({xc:.2f},{y_of(vd):.2f}) {{$4,4,4$}};")

    # Legend (3 regimes, shifted right to give crisp clearance from the e-axis arrow)
    lines += [
        r"  \fill[teal!70!black] (0.45,3.04) rectangle (0.65,3.20); \node[right,font=\sffamily\scriptsize] at (0.67,3.12) {displaced};",
        r"  \fill[violet!70!black!75] (2.02,3.04) rectangle (2.22,3.20); \node[right,font=\sffamily\scriptsize] at (2.24,3.12) {rot-only};",
        r"  \fill[orange!80!black!70] (3.44,3.04) rectangle (3.64,3.20); \node[right,font=\sffamily\scriptsize] at (3.66,3.12) {bag-of-feat.};",
        r"\end{scope}",
        r"\end{tikzpicture}",
    ]
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--fig", choices=["voting"])
    args = ap.parse_args()
    if args.check:
        check()
    if args.fig == "voting":
        emit_tikz()


if __name__ == "__main__":
    main()
