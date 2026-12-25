"""Hand-written standing balance. No external forces: joint targets only.

It senses the centre of mass over the feet and answers with ankles, hips and
arms. It cannot step, so a strong push still knocks the player over. Learned
control replaces this in the locomotion step.

One instance drives any number of players. The simulation state is read once
per step for all of them and the arithmetic runs on plain floats: the result
is bit-identical to one controller per player, about ten times faster.
"""
import math

import numpy as np

ARMS = {"l_shoulder_x": 0.10, "r_shoulder_x": -0.10, "l_elbow": 0.35, "r_elbow": 0.35}
# Order of the joint targets written for each player.
LEGS = ("l_ankle_y", "l_ankle_x", "l_hip_y", "l_hip_x", "r_ankle_y", "r_ankle_x", "r_hip_y", "r_hip_x", "lumbar_y")


class StandingBalance:
    def __init__(self, model, prefix="", kp=1.6, kd=0.45, hip=0.5, active=True):
        """`prefix` is one player prefix or a list of them."""
        prefixes = [prefix] if isinstance(prefix, str) else list(prefix)
        self.kp, self.kd, self.hip, self.active = kp, kd, hip, active
        self.root = np.array([model.body(p + "pelvis").id for p in prefixes])
        self.l_foot = np.array([model.body(p + "l_foot").id for p in prefixes])
        self.r_foot = np.array([model.body(p + "r_foot").id for p in prefixes])
        self.act = np.array([model.actuator(p + n).id for p in prefixes for n in LEGS])
        self.rest = np.array([model.actuator(p + n).id for p in prefixes for n in ARMS])
        self.rest_value = np.array([v for _ in prefixes for v in ARMS.values()])
        self.last = None

    def __call__(self, m, d):
        ctrl = d.ctrl
        ctrl[self.rest] = self.rest_value
        if not self.active:
            return
        com = d.subtree_com[self.root, :2].tolist()
        rot = d.xmat[self.root][:, (0, 3)].tolist()          # R[0, 0] and R[1, 0]
        lf = d.xpos[self.l_foot, :2].tolist()
        rf = d.xpos[self.r_foot, :2].tolist()
        last, dt, kp, kd, hip = self.last, m.opt.timestep, self.kp, self.kd, self.hip
        out = []
        for i, (cx, cy) in enumerate(com):
            if last is None:
                vx = vy = 0.0
            else:
                vx, vy = (cx - last[i][0]) / dt, (cy - last[i][1]) / dt
            yaw = math.atan2(rot[i][1], rot[i][0])
            c, s = math.cos(yaw), math.sin(yaw)
            ex = cx - (lf[i][0] + rf[i][0]) / 2
            ey = cy - (lf[i][1] + rf[i][1]) / 2
            fwd = c * ex + s * ey - 0.045            # aim at mid-foot
            side = -s * ex + c * ey
            vf, vs = c * vx + s * vy, -s * vx + c * vy
            u = max(-0.5, min(0.5, kp * fwd + kd * vf))
            w = max(-0.35, min(0.35, kp * side + kd * vs))
            leg = (-u, -w, hip * u, -0.4 * w)
            out += leg + leg + (0.3 * hip * u,)
        self.last = com
        ctrl[self.act] = out
