"""Minimal controlled dynamical system for a turtle in a circular fish bowl
(FNIP thesis-spine Note 2: Ch. 15 case study).

Combines:
  1. Constrained Dubins-like pursuit inside a circular bowl (radius R = 1)
     with bounded turning rate |u| <= w_max (min turn radius r_min = v / w_max).
  2. Contact-driven manipulation of a floating platform toward a UVB lamp spot.
  3. Two-timescale hysteresis arbitration between fast prey pursuit and slow
     homeostatic UVB deficit D(t).

Usage:
  uv run --with numpy python turtle_bowl.py --check
  uv run --with numpy python turtle_bowl.py --fig bowl
  uv run --with numpy python turtle_bowl.py --svg turtle-bowl.svg
"""

import argparse
import math
import sys
import numpy as np

R_BOWL = 1.0
UV_POS = np.array([0.48, 0.36])
UV_SIGMA = 0.28
R_TURTLE = 0.10
R_PLAT = 0.20


def wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def uv_intensity(p):
    d2 = float(np.sum((p - UV_POS) ** 2))
    return math.exp(-d2 / (2.0 * UV_SIGMA ** 2))


def steer_toward(pos, th, target, w_max, kp=4.0):
    ang = math.atan2(target[1] - pos[1], target[0] - pos[0])
    return max(-w_max, min(w_max, kp * wrap(ang - th)))


def simulate_pursuit(w_max, v_t=0.55, v_p=0.50, dt=0.02, T=12.0):
    """Pure pursuit of an agile wall-hugging fish inside the bowl."""
    pos = np.array([-0.45, -0.35])
    th = 0.2
    ang_p = 0.0
    r_p = 0.72
    w_p = v_p / r_p
    capture_t = None
    traj_t, traj_p = [], []
    for k in range(int(T / dt) + 1):
        t = k * dt
        p_pos = np.array([r_p * math.cos(ang_p), r_p * math.sin(ang_p)])
        traj_t.append(pos.copy())
        traj_p.append(p_pos.copy())
        if capture_t is None and np.linalg.norm(pos - p_pos) < 0.13:
            capture_t = t
        u = steer_toward(pos, th, p_pos, w_max, kp=4.5)
        th = wrap(th + u * dt)
        pos = pos + dt * v_t * np.array([math.cos(th), math.sin(th)])
        rad = np.linalg.norm(pos)
        if rad > R_BOWL - R_TURTLE:
            pos = pos * ((R_BOWL - R_TURTLE) / rad)
            # Gently slide tangent along the curved glass
            nrm = pos / np.linalg.norm(pos)
            dvec = np.array([math.cos(th), math.sin(th)])
            if np.dot(dvec, nrm) > 0:
                tvec = dvec - np.dot(dvec, nrm) * nrm
                if np.linalg.norm(tvec) > 1e-6:
                    th = math.atan2(tvec[1], tvec[0])
        ang_p += w_p * dt
    return np.array(traj_t), np.array(traj_p), capture_t


def simulate_arbitration(dt=0.02, T=24.0):
    """Full 24 s scenario: hunt -> UVB hysteresis switch -> push platform -> bask -> resume."""
    pos = np.array([-0.55, -0.15])
    th = 0.1
    plat = np.array([-0.05, -0.22])
    ang_p = 0.8
    r_p = 0.68
    w_p = 0.65

    D = 0.58       # slow UVB deficit (0 = satisfied, 1 = urgent)
    D_HI, D_LO = 0.72, 0.28
    mode = 0       # 0 = hunt, 1 = push/bask

    v_t = 0.62
    w_max = 3.2
    ts, P_t, P_p, P_f, Ds, modes = [], [], [], [], [], []
    switch_times = []

    for k in range(int(T / dt) + 1):
        t = k * dt
        fish = np.array([r_p * math.cos(ang_p), r_p * math.sin(ang_p)])
        # Hysteresis arbitration
        prev_mode = mode
        if mode == 0 and D >= D_HI:
            mode = 1
        elif mode == 1 and D <= D_LO:
            mode = 0
        if mode != prev_mode:
            switch_times.append((t, mode))

        ts.append(t)
        P_t.append(pos.copy())
        P_p.append(fish.copy())
        P_f.append(plat.copy())
        Ds.append(D)
        modes.append(mode)

        uv_p = uv_intensity(plat)
        if mode == 0:
            # Hunt fast fish
            u = steer_toward(pos, th, fish, w_max, kp=4.5)
            speed = v_t
            D = min(1.0, D + 0.032 * dt)
        else:
            if uv_p < 0.82:
                # Approach the side of the platform opposite UV_POS to push it under the lamp
                to_uv = UV_POS - plat
                d_uv = np.linalg.norm(to_uv) + 1e-9
                dir_uv = to_uv / d_uv
                push_pt = plat - dir_uv * (R_PLAT + 0.04)
                dist_plat = np.linalg.norm(pos - plat)
                if dist_plat <= R_PLAT + R_TURTLE + 0.03 and np.dot(plat - pos, dir_uv) > 0:
                    target = UV_POS
                    speed = 0.42
                    # Push platform toward lamp
                    plat = plat + dt * 0.34 * dir_uv
                    if np.linalg.norm(plat) > R_BOWL - R_PLAT:
                        plat = plat * ((R_BOWL - R_PLAT) / np.linalg.norm(plat))
                else:
                    target = push_pt
                    speed = v_t
                u = steer_toward(pos, th, target, w_max, kp=5.0)
                D = min(1.0, D + 0.015 * dt)
            else:
                # Platform is lit: climb on top and bask
                u = steer_toward(pos, th, plat, w_max, kp=5.0)
                d_on = np.linalg.norm(pos - plat)
                speed = 0.45 if d_on > 0.04 else 0.0
                if d_on < 0.14:
                    D = max(0.0, D - 0.11 * uv_p * dt)
                else:
                    D = min(1.0, D + 0.015 * dt)

        th = wrap(th + u * dt)
        pos = pos + dt * speed * np.array([math.cos(th), math.sin(th)])
        rad = np.linalg.norm(pos)
        if rad > R_BOWL - R_TURTLE:
            pos = pos * ((R_BOWL - R_TURTLE) / rad)
        ang_p += w_p * dt

    return np.array(ts), np.array(P_t), np.array(P_p), np.array(P_f), np.array(Ds), np.array(modes), switch_times


def run_check():
    _, _, t_tight = simulate_pursuit(w_max=3.2)   # r_min = 0.172 << R
    _, _, t_wide = simulate_pursuit(w_max=0.65)   # r_min = 0.846 ~ R
    print(f"Pursuit capture: tight turn (w_max=3.2, r_min={0.55/3.2:.3f}) t={t_tight}, wide turn (w_max=0.65, r_min={0.55/0.65:.3f}) t={t_wide}", file=sys.stderr)
    assert t_tight is not None and t_tight < 6.0
    assert t_wide is None or t_wide > t_tight * 2.0

    ts, Pt, Pp, Pf, Ds, modes, switches = simulate_arbitration()
    uv_start = uv_intensity(Pf[0])
    uv_max = max(uv_intensity(p) for p in Pf)
    print(f"Arbitration: UV(plat) start={uv_start:.3f} -> max={uv_max:.3f}, D=[{Ds.min():.3f}, {Ds.max():.3f}], switches={[(round(t,2), m) for t,m in switches]}", file=sys.stderr)
    assert uv_max > 0.82, "platform never pushed under UVB lamp"
    assert len(switches) >= 2, f"expected hunt->bask->hunt cycle, got {switches}"
    print("CHECK OK", file=sys.stderr)


def emit_tikz():
    ts, Pt, Pp, Pf, Ds, modes, switches = simulate_arbitration()
    def bx(x): return 1.65 + x * 1.45
    def by(y): return 1.65 + y * 1.45
    def tx(t): return 4.15 + (t / 24.0) * 5.0
    def dy(d): return 0.35 + d * 2.25
    def c_pts(xs, ys, k=10):
        pts = list(zip(xs, ys))[::k]
        if pts[-1] != (xs[-1], ys[-1]): pts.append((xs[-1], ys[-1]))
        return " ".join(f"({x:.3f},{y:.3f})" for x, y in pts)

    lines = [
        r"\begin{tikzpicture}[line cap=round,font=\footnotesize]",
        r"  \useasboundingbox (-0.15,-0.30) rectangle (9.75,3.45);",
        # Left: bowl geometry
        rf"  \draw[thick] ({bx(0):.3f},{by(0):.3f}) circle ({R_BOWL*1.45:.3f});",
        rf"  \fill[black!10] ({bx(UV_POS[0]):.3f},{by(UV_POS[1]):.3f}) circle ({UV_SIGMA*1.45:.3f});",
        rf"  \draw[black!40,densely dotted] ({bx(UV_POS[0]):.3f},{by(UV_POS[1]):.3f}) circle ({UV_SIGMA*1.45:.3f});",
        rf"  \node[font=\scriptsize] at ({bx(UV_POS[0]):.3f},{by(UV_POS[1]+0.36):.3f}) {{UVB}};",
        # Platform start & end
        rf"  \draw[black!45,densely dashed] ({bx(Pf[0,0]):.3f},{by(Pf[0,1]):.3f}) circle ({R_PLAT*1.45:.3f});",
        rf"  \draw[thick,black!75] ({bx(Pf[-1,0]):.3f},{by(Pf[-1,1]):.3f}) circle ({R_PLAT*1.45:.3f});",
        rf"  \draw[->,black!55,densely dotted] ({bx(Pf[0,0]):.3f},{by(Pf[0,1]):.3f}) -- ({bx(Pf[-1,0]):.3f},{by(Pf[-1,1]):.3f});",
        # Turtle path
        rf"  \draw[thick] plot coordinates {{{c_pts([bx(p[0]) for p in Pt], [by(p[1]) for p in Pt], k=4)}}};",
        rf"  \fill ({bx(Pt[0,0]):.3f},{by(Pt[0,1]):.3f}) circle (1.4pt);",
        rf"  \node[above] at ({bx(0):.3f},3.15) {{Fish bowl ($R=1$)}};",
        # Right: slow UVB deficit D(t) with hysteresis thresholds
        r"  \draw[->] (4.15,0.35) -- (9.35,0.35) node[right] {$t$};",
        r"  \draw[->] (4.15,0.35) -- (4.15,2.80) node[above] {$D$};",
        rf"  \draw ({tx(12):.3f},0.35) -- ({tx(12):.3f},0.30) node[below] {{$12$}};",
        rf"  \draw ({tx(24):.3f},0.35) -- ({tx(24):.3f},0.30) node[below] {{$24$}};",
        rf"  \draw (4.15,{dy(0.28):.3f}) -- (4.10,{dy(0.28):.3f}) node[left] {{$D_{{\mathrm{{lo}}}}$}};",
        rf"  \draw (4.15,{dy(0.72):.3f}) -- (4.10,{dy(0.72):.3f}) node[left] {{$D_{{\mathrm{{hi}}}}$}};",
        rf"  \draw[black!40,densely dashed] (4.15,{dy(0.28):.3f}) -- (9.15,{dy(0.28):.3f});",
        rf"  \draw[black!40,densely dashed] (4.15,{dy(0.72):.3f}) -- (9.15,{dy(0.72):.3f});",
        rf"  \draw[thick] plot coordinates {{{c_pts([tx(t) for t in ts], [dy(d) for d in Ds], k=12)}}};",
        r"  \node[above] at (6.65,2.85) {Slow UVB deficit and hysteresis};",
        r"\end{tikzpicture}",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


def write_svg(path):
    ts, Pt, Pp, Pf, Ds, modes, _ = simulate_arbitration()
    def bx(x): return 145.0 + x * 105.0
    def by(y): return 132.0 - y * 105.0
    def tx(t): return 320.0 + (t / 24.0) * 290.0
    def dy(d): return 208.0 - d * 160.0

    idxs = list(range(0, len(ts), 10))
    if idxs[-1] != len(ts) - 1: idxs.append(len(ts) - 1)
    kt = ";".join(f"{ts[i]/24.0:.4f}" for i in idxs)
    dur = "10s"
    axis_c = "#7b848e"
    turtle_c, fish_c, uv_c = "#21918c", "#c45ab3", "#e6b800"

    def pth(xs, ys, k=8):
        return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in list(zip(xs, ys))[::k])

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 650 262" width="650" height="262" role="img" aria-label="Animated turtle pursuing fish, pushing floating platform under UVB lamp, and basking as slow deficit drains">',
        f'<g font-family="ui-sans-serif,system-ui,sans-serif" font-size="11" fill="{axis_c}">',
        '<text x="145" y="18" text-anchor="middle" font-weight="600">Fish bowl: hunt, push platform, bask</text>',
        '<text x="465" y="18" text-anchor="middle" font-weight="600">Slow UVB deficit D(t)</text>',
        # Bowl and UVB spot
        f'<circle cx="{bx(0):.1f}" cy="{by(0):.1f}" r="{R_BOWL*105:.1f}" fill="none" stroke="{axis_c}" stroke-width="1.8"/>',
        f'<circle cx="{bx(UV_POS[0]):.1f}" cy="{by(UV_POS[1]):.1f}" r="{UV_SIGMA*105:.1f}" fill="{uv_c}" opacity="0.22" stroke="{uv_c}" stroke-width="1" stroke-dasharray="4,3"/>',
        f'<text x="{bx(UV_POS[0]):.1f}" y="{by(UV_POS[1]+0.38):.1f}" text-anchor="middle" font-size="9" fill="{uv_c}">UVB</text>',
        # Faint turtle path
        f'<path d="{pth([bx(p[0]) for p in Pt], [by(p[1]) for p in Pt])}" fill="none" stroke="{turtle_c}" stroke-width="1.1" opacity="0.4"/>',
        # Platform (moving circle)
        f'<circle cx="{bx(Pf[0,0]):.1f}" cy="{by(Pf[0,1]):.1f}" r="{R_PLAT*105:.1f}" fill="{uv_c}" fill-opacity="0.16" stroke="{axis_c}" stroke-width="1.6">'
        f'<animate attributeName="cx" values="{";".join(f"{bx(Pf[i,0]):.1f}" for i in idxs)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
        f'<animate attributeName="cy" values="{";".join(f"{by(Pf[i,1]):.1f}" for i in idxs)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></circle>',
        # Fish (moving dot)
        f'<circle cx="{bx(Pp[0,0]):.1f}" cy="{by(Pp[0,1]):.1f}" r="4.5" fill="{fish_c}" stroke="#57606a" stroke-width="0.9">'
        f'<animate attributeName="cx" values="{";".join(f"{bx(Pp[i,0]):.1f}" for i in idxs)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
        f'<animate attributeName="cy" values="{";".join(f"{by(Pp[i,1]):.1f}" for i in idxs)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></circle>',
        # Turtle (moving larger dot)
        f'<circle cx="{bx(Pt[0,0]):.1f}" cy="{by(Pt[0,1]):.1f}" r="8.0" fill="{turtle_c}" stroke="#57606a" stroke-width="1.2">'
        f'<animate attributeName="cx" values="{";".join(f"{bx(Pt[i,0]):.1f}" for i in idxs)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
        f'<animate attributeName="cy" values="{";".join(f"{by(Pt[i,1]):.1f}" for i in idxs)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></circle>',
        # Deficit plot axes + thresholds
        f'<line x1="320" y1="208" x2="620" y2="208" stroke="{axis_c}"/><line x1="320" y1="208" x2="320" y2="40" stroke="{axis_c}"/>',
        '<text x="625" y="212">t</text><text x="316" y="34" text-anchor="middle">D</text>',
        f'<text x="{tx(12):.1f}" y="223" text-anchor="middle">12</text><text x="{tx(24):.1f}" y="223" text-anchor="middle">24</text>',
        f'<line x1="320" y1="{dy(0.28):.1f}" x2="610" y2="{dy(0.28):.1f}" stroke="{axis_c}" stroke-width="0.9" stroke-dasharray="4,3"/>',
        f'<line x1="320" y1="{dy(0.72):.1f}" x2="610" y2="{dy(0.72):.1f}" stroke="{axis_c}" stroke-width="0.9" stroke-dasharray="4,3"/>',
        f'<text x="313" y="{dy(0.28)+3:.1f}" text-anchor="end" font-size="9">lo</text>',
        f'<text x="313" y="{dy(0.72)+3:.1f}" text-anchor="end" font-size="9">hi</text>',
        f'<path d="{pth([tx(t) for t in ts], [dy(d) for d in Ds])}" fill="none" stroke="{turtle_c}" stroke-width="2.0"/>',
        f'<circle cx="{tx(0):.1f}" cy="{dy(Ds[0]):.1f}" r="4.8" fill="{turtle_c}" stroke="#57606a" stroke-width="1.1">'
        f'<animate attributeName="cx" values="{";".join(f"{tx(ts[i]):.1f}" for i in idxs)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/>'
        f'<animate attributeName="cy" values="{";".join(f"{dy(Ds[i]):.1f}" for i in idxs)}" keyTimes="{kt}" dur="{dur}" repeatCount="indefinite"/></circle>',
        '<text x="325" y="252" text-anchor="middle" font-size="10">Teal = turtle; magenta = fast fish; yellow ring = UVB lamp; floating disk moves when pushed toward the lamp.</text>',
        '</g></svg>\n',
    ]
    with open(path, "w") as f:
        f.write("\n".join(parts))
    print(f"wrote {path}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--fig", choices=["bowl"])
    ap.add_argument("--svg")
    args = ap.parse_args()
    if args.check: run_check()
    if args.svg: write_svg(args.svg)
    if args.fig == "bowl": emit_tikz()


if __name__ == "__main__":
    main()
