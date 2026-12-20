"""Minimal sensorimotor graph-memory and lateral-voting experiment
(FNIP Ch. 9, Volume Two pilot: tbp.monty).

Implements a 2D planar analogue of the evidence-based Learning Module
(Leadholm et al. 2025, arXiv:2507.04494, Sec. 3.2-3.5; Clay et al. 2024,
arXiv:2412.18354, Sec. 10.2) across four objects sharing an identical
[-1, 1]^2 body with zero, one, or two high-curvature handle/knob features:

  0: Can  (0 knobs)
  1: Mug  (1 knob at +x)
  2: Vase (2 opposite knobs at +x, -x)
  3: Pot  (2 adjacent knobs at +x, +y)

Compares three inference regimes on a true Pot rotated by 90 deg CCW:
  1. Single LM (sequential walk of 4 observations, steps 0-3): ambiguous
     until it visits both knobs (resolves Pot at step 3).
  2. Three LMs with displacement-transformed lateral voting (1 step):
     immediately isolates (Pot, R=90 deg).
  3. Three LMs with bag-of-features voting (displacement omitted):
     ties Mug, Vase, and Pot at 4.0 across 5 object-pose pairs.

Usage:
  uv run --with numpy python scripts/fnip/figures/monty_voting.py --check
  uv run --with numpy python scripts/fnip/figures/monty_voting.py --fig voting
"""

import argparse
import sys
import numpy as np

OBJECTS = ["Can", "Mug", "Vase", "Pot"]
ANGLES_DEG = [0, 90, 180, 270]
EPS_SEARCH = 0.25
SIGMA_VOTE = 0.28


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
    knob_px = (np.array([1.45, 0.0]), np.array([1.0, 0.0]), 1.0)
    knob_mx = (np.array([-1.45, 0.0]), np.array([-1.0, 0.0]), 1.0)
    knob_py = (np.array([0.0, 1.45]), np.array([0.0, 1.0]), 1.0)
    return {
        "Can": list(base),
        "Mug": list(base) + [knob_px],
        "Vase": list(base) + [knob_px, knob_mx],
        "Pot": list(base) + [knob_px, knob_py],
    }


def pose_and_feature_delta(obs_n, obs_c, mod_n, mod_c):
    """Leadholm et al. (2025) Eqs. (5)-(6):
    pose mismatch can be negative; non-pose feature match is non-negative."""
    pose_align = float(np.dot(obs_n, mod_n))  # in [-1, 1]
    de_r = 1.0 if pose_align > 0.95 else -1.5
    de_n = 1.0 if abs(obs_c - mod_c) < 0.25 else 0.0
    return de_r + de_n


def init_hypotheses(models, obs_n, obs_c):
    """Initialize one hypothesis per matching-normal model point and discrete rotation.
    Following Leadholm et al. (2025) Eqs. (5)-(6), non-pose feature mismatch contributes
    0 rather than eliminating the hypothesis, so e takes values in {1.0, 2.0}."""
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


def step_evidence(hyps, models, disp_b, obs_n, obs_c):
    """Displacement + local match update (Eqs. 4-6)."""
    for h in hyps:
        Rinv = h["R"].T
        h["x"] = h["x"] + Rinv @ disp_b
        n_m = Rinv @ obs_n
        pts = models[h["obj"]]
        best = -2.0
        found = False
        for x_i, n_i, c_i in pts:
            if np.linalg.norm(x_i - h["x"]) < EPS_SEARCH:
                found = True
                de = pose_and_feature_delta(n_m, obs_c, n_i, c_i)
                if de > best:
                    best = de
        h["e"] += best if found else -1.5


def normalize_evidences(hyps):
    es = np.array([h["e"] for h in hyps], dtype=float)
    lo, hi = float(es.min()), float(es.max())
    if hi - lo < 1e-9:
        return np.zeros_like(es)
    return 2.0 * (es - lo) / (hi - lo) - 1.0


def apply_votes(lm_hyps, lm_pos, all_hyps, all_pos, sender_idx, use_displacement=True):
    """Leadholm et al. (2025) Sec. 3.5 lateral voting from sender_idx to every other LM."""
    out = [dict(h, x=h["x"].copy()) for h in lm_hyps]
    src = all_hyps[sender_idx]
    norm_e = normalize_evidences(src)
    d_b = lm_pos - all_pos[sender_idx]
    for i, h in enumerate(out):
        if use_displacement:
            best_w = 0.0
            best_v = 0.0
            for j, sh in enumerate(src):
                if sh["obj"] != h["obj"] or sh["deg"] != h["deg"]:
                    continue
                x_hat = sh["x"] + sh["R"].T @ d_b
                dist = float(np.linalg.norm(x_hat - h["x"]))
                if dist < EPS_SEARCH:
                    w = float(np.exp(-0.5 * (dist / SIGMA_VOTE) ** 2))
                    if w > best_w:
                        best_w = w
                        best_v = norm_e[j]
            h["e"] += best_v * best_w if best_w > 0.0 else -1.0
        else:
            # Bag-of-features ablation: ignore pose displacement AND rotation alignment
            matching = [norm_e[j] for j, sh in enumerate(src) if sh["obj"] == h["obj"]]
            h["e"] += max(matching) if matching else -1.0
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


def run_experiment():
    models = build_models()
    true_obj, true_deg = "Pot", 90
    # 3 body-frame sensor patches on rotated Pot (90 deg CCW):
    #   +x knob -> (0, +1.45), normal (0, +1), c=1
    #   +y knob -> (-1.45, 0), normal (-1, 0), c=1
    #   -y flat -> (1.0, 0.0), normal (+1, 0), c=0
    p1 = observe(models, true_obj, true_deg, [1.45, 0.0])  # knob 1
    p2 = observe(models, true_obj, true_deg, [0.0, 1.45])  # knob 2
    p3 = observe(models, true_obj, true_deg, [0.0, -1.0])  # flat back wall

    # 1. Single LM sequential walk: flat wall -> flat wall -> knob 1 -> knob 2
    w_pts = [
        observe(models, true_obj, true_deg, [0.0, -1.0]),
        observe(models, true_obj, true_deg, [0.7, -1.0]),
        observe(models, true_obj, true_deg, [1.45, 0.0]),
        observe(models, true_obj, true_deg, [0.0, 1.45]),
    ]
    h_seq = init_hypotheses(models, w_pts[0][1], w_pts[0][2])
    seq_history = [object_scores(h_seq)]
    for t in range(1, len(w_pts)):
        disp = w_pts[t][0] - w_pts[t - 1][0]
        step_evidence(h_seq, models, disp, w_pts[t][1], w_pts[t][2])
        seq_history.append(object_scores(h_seq))

    # 2. Three LMs at t=0 simultaneously observing p1, p2, p3
    lms_init = [init_hypotheses(models, p[1], p[2]) for p in (p1, p2, p3)]
    lm_pos = [p[0] for p in (p1, p2, p3)]
    lm1_pre = object_scores(lms_init[0])

    # 2a. Displacement-transformed lateral voting (into LM 0 from LM 1 and LM 2)
    h_vote = apply_votes(lms_init[0], lm_pos[0], lms_init, lm_pos, 1, use_displacement=True)
    h_vote = apply_votes(h_vote, lm_pos[0], lms_init, lm_pos, 2, use_displacement=True)
    scores_vote = object_scores(h_vote)
    top_vote = best_hyp(h_vote)

    # 2b. Bag-of-features voting ablation (no displacement)
    h_bof = apply_votes(lms_init[0], lm_pos[0], lms_init, lm_pos, 1, use_displacement=False)
    h_bof = apply_votes(h_bof, lm_pos[0], lms_init, lm_pos, 2, use_displacement=False)
    scores_bof = object_scores(h_bof)

    return {
        "true": (true_obj, true_deg),
        "p": (p1, p2, p3),
        "seq_history": seq_history,
        "lm1_pre": lm1_pre,
        "scores_vote": scores_vote,
        "top_vote": top_vote,
        "vote_hyps": h_vote,
        "scores_bof": scores_bof,
        "bof_hyps": h_bof,
    }


def check():
    res = run_experiment()
    sv = res["scores_vote"]
    sb = res["scores_bof"]
    tv = res["top_vote"]
    sh = res["seq_history"]
    print("True:", res["true"])
    print("LM0 pre-vote:", {k: round(v, 2) for k, v in res["lm1_pre"].items()})
    print("Single-LM walk:")
    for t, sc in enumerate(sh):
        print(f"  step {t}:", {k: round(v, 2) for k, v in sc.items()})
    print("3-LM displaced voting:", {k: round(v, 2) for k, v in sv.items()}, "top:", (tv["obj"], tv["deg"]))
    print("3-LM bag-of-features: ", {k: round(v, 2) for k, v in sb.items()})
    # Assertions
    assert res["lm1_pre"]["Mug"] == res["lm1_pre"]["Vase"] == res["lm1_pre"]["Pot"], "Pre-vote must be 3-way tied"
    assert sv["Pot"] > sv["Vase"] + 1.5, "Displaced voting must isolate Pot over Vase"
    assert sv["Pot"] > sv["Mug"] + 1.5, "Displaced voting must isolate Pot over Mug"
    assert (tv["obj"], tv["deg"]) == ("Pot", 90), f"Wrong top pose: {tv['obj']}, {tv['deg']}"
    assert abs(sb["Pot"] - sb["Vase"]) < 1e-9, "Bag-of-features must tie Pot and Vase"
    # Verify unique top hypothesis under displaced voting
    top_e = max(h["e"] for h in res["vote_hyps"])
    winners = [(h["obj"], h["deg"]) for h in res["vote_hyps"] if abs(h["e"] - top_e) < 1e-9]
    assert winners == [("Pot", 90)], f"Expected unique winner (Pot, 90), got {winners}"
    # Bag-of-features must have multiple tied winners (object + rotation ambiguity)
    bof_top_e = max(h["e"] for h in res["bof_hyps"])
    bof_winners = sorted(set((h["obj"], h["deg"]) for h in res["bof_hyps"] if abs(h["e"] - bof_top_e) < 1e-9))
    print("Bag-of-features tied winners:", bof_winners)
    assert len(bof_winners) >= 2
    print("CHECK OK")


def emit_tikz():
    res = run_experiment()
    sv = res["scores_vote"]
    sb = res["scores_bof"]
    lines = [
        r"\begin{tikzpicture}[x=1cm,y=1cm,font=\sffamily\footnotesize,>=Latex]",
        r"% Left panel: rotated Pot (90 deg CCW) with 3 sensors and displacement arrows",
        r"\begin{scope}[shift={(0,0)}]",
        r"  \node[font=\sffamily\footnotesize\bfseries] at (0,2.25) {True object: Pot ($R=90^\circ$)};",
        r"  \draw[gray!60,line width=0.9pt,fill=gray!8] (-1,-1) rectangle (1,1);",
        r"  % Knobs on rotated Pot: (0, +1.45) and (-1.45, 0)",
        r"  \fill[teal!70!black] (0,1.45) circle (3.2pt);",
        r"  \draw[teal!70!black,line width=0.8pt] (0,1.0) -- (0,1.45);",
        r"  \fill[teal!70!black] (-1.45,0) circle (3.2pt);",
        r"  \draw[teal!70!black,line width=0.8pt] (-1.0,0) -- (-1.45,0);",
        r"  % Three SM patches",
        r"  \fill[orange!85!black] (0,1.45) circle (2.2pt) node[above=4pt] {$\mathrm{SM}_1$};",
        r"  \fill[violet!80!black] (-1.45,0) circle (2.2pt) node[left=4pt] {$\mathrm{SM}_2$};",
        r"  \fill[blue!70!black] (1.0,0) circle (2.2pt) node[right=4pt] {$\mathrm{SM}_3$};",
        r"  % Instantaneous displacement vectors into SM1",
        r"  \draw[->,violet!80!black,dashed,line width=0.8pt] (-1.40,0.08) -- (-0.08,1.38) node[midway,above left=6pt,fill=white,inner sep=1pt] {${}^B d_{2\to 1}$};",
        r"  \draw[->,blue!70!black,dashed,line width=0.8pt] (0.94,0.08) -- (0.08,1.38) node[midway,above right=6pt,fill=white,inner sep=1pt] {${}^B d_{3\to 1}$};",
        r"\end{scope}",
        r"% Right panel: Object max-evidence comparison (displaced vs bag-of-features)",
        r"\begin{scope}[shift={(4.0,-1.15)}]",
        r"  \node[font=\sffamily\footnotesize\bfseries] at (2.4,3.4) {Max evidence after 1 voting step};",
        r"  \draw[->] (0,0.49) -- (4.8,0.49) node[right] {object};",
        r"  \draw[->] (0,-0.15) -- (0,2.85) node[above] {$e$};",
        r"  \draw[gray!35,dashed] (0,0.00) -- (4.7,0.00);",
        r"  \draw[gray!35,dashed] (0,1.47) -- (4.7,1.47);",
        r"  \draw[gray!35,dashed] (0,2.45) -- (4.7,2.45);",
    ]
    # Scale e in [-1.0, 4.5] -> y in [0, 2.7], baseline at e=0 (y=0.49)
    def ey(e):
        return max(0.0, min(2.7, (e + 1.0) / 5.5 * 2.7))
    y0 = ey(0.0)
    lines.append(r"  \node[left,font=\sffamily\scriptsize] at (0,0.00) {$-1.0$};")
    lines.append(r"  \node[left,font=\sffamily\scriptsize] at (0,0.49) {$0.0$};")
    lines.append(r"  \node[left,font=\sffamily\scriptsize] at (0,1.47) {$2.0$};")
    lines.append(r"  \node[left,font=\sffamily\scriptsize] at (0,2.45) {$4.0$};")
    for idx, name in enumerate(OBJECTS):
        xc = 0.65 + idx * 1.1
        yv = ey(sv[name])
        yb = ey(sb[name])
        vcol = "red!65!black!75" if sv[name] < 0 else "teal!70!black"
        vlbl = "red!65!black" if sv[name] < 0 else "teal!60!black"
        vpos = "below" if sv[name] < 0 else "above"
        lines.append(f"  \\fill[{vcol}] ({xc-0.24:.2f},{y0:.2f}) rectangle ({xc-0.02:.2f},{yv:.2f});")
        lines.append(f"  \\fill[orange!80!black!70] ({xc+0.02:.2f},{y0:.2f}) rectangle ({xc+0.24:.2f},{yb:.2f});")
        lines.append(f"  \\node[below] at ({xc:.2f},-0.22) {{{name}}};")
        lines.append(f"  \\node[{vpos},font=\\sffamily\\tiny,{vlbl}] at ({xc-0.17:.2f},{yv:.2f}) {{${sv[name]:.1f}$}};")
        lines.append(f"  \\node[above,font=\\sffamily\\tiny,orange!70!black] at ({xc+0.17:.2f},{yb:.2f}) {{${sb[name]:.1f}$}};")
    lines.append(r"  \fill[teal!70!black] (0.55,2.95) rectangle (0.78,3.13); \node[right,font=\sffamily\scriptsize] at (0.80,3.04) {displaced};")
    lines.append(r"  \fill[orange!80!black!70] (2.35,2.95) rectangle (2.58,3.13); \node[right,font=\sffamily\scriptsize] at (2.60,3.04) {bag-of-features};")
    lines.append(r"\end{scope}")
    lines.append(r"\end{tikzpicture}")
    sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--fig", choices=["voting"])
    args = ap.parse_args()
    if args.check:
        check()
    if args.fig == "voting":
        emit_tikz()
