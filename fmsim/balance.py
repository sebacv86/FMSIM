"""Hand-written standing balance. No external forces: joint targets only.

It senses the centre of mass over the feet and answers with ankles, hips and
arms. It cannot step, so a strong push still knocks the player over. Learned
control replaces this in the locomotion step.
"""
import math

import numpy as np

ARMS = {"l_shoulder_x": 0.10, "r_shoulder_x": -0.10, "l_elbow": 0.35, "r_elbow": 0.35}


class StandingBalance:
    def __init__(self, model, prefix="", kp=1.6, kd=0.45, hip=0.5, active=True):
        self.kp, self.kd, self.hip, self.active = kp, kd, hip, active
        self.root = model.body(prefix + "pelvis").id
        self.feet = [model.body(prefix + s + "_foot").id for s in "lr"]
        self.dof = model.joint(prefix + "root").dofadr[0]
        self.act = {n: model.actuator(prefix + n).id for n in
                    ("l_ankle_y", "r_ankle_y", "l_ankle_x", "r_ankle_x", "l_hip_y", "r_hip_y",
                     "l_hip_x", "r_hip_x", "lumbar_y")}
        self.rest = {model.actuator(prefix + n).id: v for n, v in ARMS.items()}
        ids = np.arange(model.nbody)
        self.bodies = ids[model.body_rootid == self.root]
        self.mass = model.body_mass[self.bodies] / model.body_mass[self.bodies].sum()
        self.last = None

    def __call__(self, m, d):
        for i, v in self.rest.items():
            d.ctrl[i] = v
        if not self.active:
            return
        com = d.subtree_com[self.root]
        vel = np.zeros(2) if self.last is None else (com[:2] - self.last) / m.opt.timestep
        self.last = com[:2].copy()
        R = d.xmat[self.root].reshape(3, 3)
        yaw = math.atan2(R[1, 0], R[0, 0])
        c, s = math.cos(yaw), math.sin(yaw)
        foot = (d.xpos[self.feet[0]] + d.xpos[self.feet[1]]) / 2
        ex, ey = com[0] - foot[0], com[1] - foot[1]
        fwd = c * ex + s * ey - 0.045            # aim at mid-foot
        side = -s * ex + c * ey
        vf, vs = c * vel[0] + s * vel[1], -s * vel[0] + c * vel[1]
        u = max(-0.5, min(0.5, self.kp * fwd + self.kd * vf))
        w = max(-0.35, min(0.35, self.kp * side + self.kd * vs))
        a, q = self.act, d.ctrl
        for k in "lr":
            q[a[k + "_ankle_y"]] = -u
            q[a[k + "_ankle_x"]] = -w
            q[a[k + "_hip_y"]] = self.hip * u
            q[a[k + "_hip_x"]] = -0.4 * w
        q[a["lumbar_y"]] = 0.3 * self.hip * u
