"""Search for kick settings: cross-entropy search over the kick in `fmclaude/gaits.json`.

Not a test and not part of the simulator. Each candidate plays the whole
sequence (walk to the ball, line up, swing) on three balls. Only the speed the
swing itself gives the ball counts.

    python tune_kick.py 24 10             # 24 generations, aim for 10 m/s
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

KEYS = ["back_time", "hit_time", "back_hip", "back_knee", "hit_hip", "hit_knee", "hit_ankle", "gain", "bx", "by", "creep", "knee_at"]
SIG = [0.03, 0.03, 0.15, 0.25, 0.2, 0.08, 0.12, 0.5, 0.05, 0.02, 0.04, 0.1]
LO = [0.05, 0.08, -1.0, 0.3, 0.2, 0.0, -0.7, 0.8, 0.25, -0.2, 0.04, -0.5]
HI = [0.30, 0.40, 0.2, 2.3, 1.6, 0.8, 0.44, 6.0, 0.80, -0.04, 0.3, 0.6]
CASES = (((1.3, -0.08), (14, 0)), ((1.4, 0.10), (14, 1)), ((1.0, -0.9), (10, -8)))
W = None
def init():
    global W
    from fmclaude.world import World
    W = World([dict(prefix="p_")], striker=False)
def cost(args):
    x, target = args
    import mujoco
    from fmclaude.player import Player
    w = W; k = dict(zip(KEYS, x)); total = 0.0
    for ball, aim in CASES:
        mujoco.mj_resetData(w.model, w.data); w.controllers.clear()
        w.place_ball((*ball, 0.11))
        p = Player(w, "p_"); p.kick.update(k); p.gait.kick.update({a: k[a] for a in KEYS if a in p.gait.kick})
        toes = [w.model.body("p_l_toes").id, w.model.body("p_r_toes").id]
        w.step(300); p.kick_to(aim)
        u = np.array(aim) - np.array(ball); u = u / np.hypot(*u); n = np.array([-u[1], u[0]])
        best = np.zeros(3); fell = False; t_kick = None; near = 1.0; leg = None; t_hit = None
        while w.data.time < 14:
            w.step(5)
            if p.gait.kicking:
                leg = 1 - p.gait.stance
                near = min(near, 1.0, float(np.linalg.norm(w.data.xpos[toes[leg]] - w.ball_pos)))
            if p.gait.kicks and t_kick is None: t_kick = w.data.time
            v = w.ball_vel
            # Only what the kicking swing gives the ball counts, not a later stumble into it.
            if (p.gait.kicking or (t_kick and w.data.time < t_kick + 0.1)) and v[:2] @ u > best[:2] @ u: best = v.copy()
            if p.fallen: fell = True; break
            if t_kick and w.data.time > t_kick + 2.5: break
        c = 3.0 * abs(best[:2] @ u - target) + 3.0 * abs(best[:2] @ n) + 1.0 * abs(best[2])
        if np.linalg.norm(best) < 1.0: c += 40.0 * max(0.0, near - 0.15)
        if t_kick is None: c += 30.0
        if fell: c += 40.0
        total += c + 0.3 * (t_kick or 14)
    return total / len(CASES)

if __name__ == "__main__":
    gens, target = int(sys.argv[1]), float(sys.argv[2])
    data = json.loads(GAITS.read_text())
    mu = np.array([data["kick"][k] for k in KEYS])
    sig, lo, hi = map(np.array, (SIG, LO, HI))
    rng = np.random.default_rng(2)
    pop, elite = 56, 10
    best, bestx = 1e9, mu.copy()
    with Pool(14, initializer=init) as pool:
        for g in range(gens):
            t0 = time.time()
            X = np.clip(mu + sig * rng.standard_normal((pop, len(mu))), lo, hi)
            X[0] = bestx
            c = np.array(pool.map(cost, [(x, target) for x in X]))
            o = np.argsort(c)
            E = X[o[:elite]]
            if c[o[0]] < best:
                best, bestx = c[o[0]], X[o[0]].copy()
            mu = 0.5 * mu + 0.5 * E.mean(0)
            sig = np.maximum(0.6 * sig + 0.4 * E.std(0), np.array(SIG) * 0.05)
            print(f"gen {g} best {best:.2f} median {np.median(c):.1f} ({time.time() - t0:.0f} s)", flush=True)
            data["kick"].update(zip(KEYS, [round(float(v), 4) for v in bestx]))
            GAITS.write_text(json.dumps(data, indent=1))
