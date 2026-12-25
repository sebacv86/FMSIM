"""Search for gait settings: cross-entropy search over the numbers in `fmclaude/gaits.json`.

Not a test and not part of the simulator. It runs the real simulation many
times on random courses (start, hold a speed, turn, slow down, stop) and keeps
the settings that fall least and follow the asked speed best.

    python tune_gait.py 2.6 2.6 20        # retune the 2.6 m/s set, courses up to 2.6 m/s, 20 generations

The named sets are overwritten in place; the others stay as they are.
"""
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
GAITS = Path(__file__).resolve().parent / "fmclaude" / "gaits.json"

KEYS = ["swing_time", "swing_hip", "swing_knee", "swing_ankle", "reach_hip", "reach_knee", "reach_ankle",
        "stance_knee", "stance_ankle", "lean", "cd", "cv", "cd_side", "cv_side", "push", "arm",
        "push_knee", "reach_time", "kp_swing", "kd_swing", "kp_torso", "kd_torso", "speed"]
SIG = [0.04, 0.15, 0.2, 0.1, 0.1, 0.08, 0.1, 0.05, 0.05, 0.05, 0.15, 0.08, 0.15, 0.08, 0.1, 0.1, 0.08, 0.08, 60, 6, 120, 12, 0.3]
LO = [0.08, -0.2, 0.0, -0.5, -0.6, 0.0, -0.5, 0.0, -0.5, -0.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.03, 100, 5, 300, 20, 0.0]
HI = [0.60, 1.6, 2.3, 0.4, 0.8, 1.0, 0.4, 0.8, 0.3, 0.5, 1.5, 0.8, 1.5, 0.8, 0.7, 1.2, 0.8, 0.6, 900, 60, 2000, 200, 6.0]
ACCEL, BRAKE = 1.0, 0.8

def courses(rng, vmax, vmin, n=5):
    """Random courses: start, hold a speed with a turn, drop to a slower one, stop."""
    out = []
    for i in range(n):
        v1 = vmax if i == 0 else float(rng.uniform(vmin, vmax)); v2 = float(rng.choice([0.0, 0.7, 1.3]))
        h1 = float(rng.uniform(-0.6, 0.6)); t = float(rng.uniform(0.3, 0.8)); plan = [(t, 0, 0)]
        t += v1 / ACCEL + rng.uniform(1.0, 3.0); plan.append((t, v1, 0))
        t += rng.uniform(1.5, 3.0); plan.append((t, v1, h1))
        if v2: t += (v1 - v2) / BRAKE + rng.uniform(1.0, 2.5); plan.append((t, v2, h1))
        t += (v2 or v1) / BRAKE + 2.0; plan.append((t, 0, h1))
        out.append((int(rng.integers(2)), [(float(a), b, c) for a, b, c in plan]))
    return out
W = None
def init():
    global W
    from fmclaude.world import World
    W = World([dict(prefix="p_")], striker=False)
def cost(args):
    table, plans = args
    import mujoco
    from fmclaude.gait import Gait
    from fmclaude.player import gait_for
    w = W; m, d = w.model, w.data; pel = m.body("p_pelvis").id; total = 0.0; dt = m.opt.timestep
    for first, plan in plans:
        mujoco.mj_resetData(m, d); w.controllers.clear(); w.place_ball((0, 30, 0.11))
        g = Gait(m, "p_", gait_for(0.0, table), first); g.heading = 0.0; w.controllers.append(g)
        v = 0.0; T = plan[-1][0]; n = round(T * 1000); k = 0; err = 0.0; cnt = 0; fell = False
        last = d.xpos[pel][:2].copy(); yawerr = 0.0; still = 0.0
        for i in range(n):
            t = i * dt
            while t >= plan[k][0]: k += 1
            _, vt, ht = plan[k]
            v += max(-BRAKE * dt, min(ACCEL * dt, vt - v))
            g.heading += max(-1.2 * dt, min(1.2 * dt, ht - g.heading))
            g.p = dict(g.p, **gait_for(v, table))
            w.step()
            if d.xpos[pel][2] < 0.65: fell = True; break
            if i % 500 == 499:                              # every half second
                now = d.xpos[pel][:2].copy(); step = now - last; last = now
                hx, hy = math.cos(g.heading), math.sin(g.heading)
                va = (step[0] * hx + step[1] * hy) / 0.5; vs = (-step[0] * hy + step[1] * hx) / 0.5
                err += abs(va - v) + 0.5 * abs(vs); cnt += 1
                R = d.xmat[pel]; yaw = math.atan2(R[3], R[0])
                yawerr += abs((g.heading - yaw + math.pi) % (2 * math.pi) - math.pi)
        if fell:
            total += 300.0 + 1000.0 * (1.0 - i / n)
        else:
            total += 30.0 * err / cnt + 10.0 * yawerr / cnt
    return total / len(plans)
def build(base, free, x):
    t = []; j = 0
    for v, p in base:
        if v in free:
            p = dict(p, **dict(zip(KEYS, x[j:j + len(KEYS)]))); j += len(KEYS)
        t.append((v, p))
    return t

if __name__ == "__main__":
    free = [float(v) for v in sys.argv[1].split(",")]
    vmax, gens = float(sys.argv[2]), int(sys.argv[3])
    scale = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
    vmin = min(1.4, vmax)
    data = json.loads(GAITS.read_text())
    base = sorted((float(v), p) for v, p in data["gaits"].items())
    mu = np.concatenate([[p[k] for k in KEYS] for v, p in base if v in free])
    nf = len(free)
    sig0 = np.array(SIG * nf) * scale
    sig, lo, hi = sig0.copy(), np.array(LO * nf), np.array(HI * nf)
    rng = np.random.default_rng(3)
    pop, elite = 56, 10
    with Pool(14, initializer=init) as pool:
        for g in range(gens):
            t0 = time.time()
            X = np.clip(mu + sig * rng.standard_normal((pop, len(mu))), lo, hi)
            X[0] = mu
            plans = courses(rng, vmax, vmin)            # new courses every generation
            c = np.array(pool.map(cost, [(build(base, free, x), plans) for x in X]))
            o = np.argsort(c)
            E = X[o[:elite]]
            mu = 0.5 * mu + 0.5 * E.mean(0)
            sig = np.maximum(0.6 * sig + 0.4 * E.std(0), sig0 * 0.05)
            print(f"gen {g} best {c[o[0]]:.1f} elite {c[o[:elite]].mean():.1f} median {np.median(c):.1f} "
                  f"({time.time() - t0:.0f} s)", flush=True)
            data["gaits"] = {f"{v:.1f}": {k: round(float(p[k]), 4) for k in p} for v, p in build(base, free, X[o[0]])}
            GAITS.write_text(json.dumps(data, indent=1))
