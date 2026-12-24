"""Hand-written locomotion. Joint torques only: no external forces, no aids.

A finite-state walking controller in the style of SIMBICON (Yin, Loken and van
de Panne, 2007). Each step has two states per leg: swing, then wait for the
foot to strike. The pose targets are simple; balance comes from two feedback
rules:

- the torso is held upright in world axes by the stance hip;
- the swing foot is placed further ahead (or aside) the further and faster the
  centre of mass runs away from the stance foot.

Everything goes through the model's own actuators, so the peak joint torques
of `humanoid.py` still limit what the player can do. This is temporary: learned
control replaces it in the locomotion step of PLAN.md.
"""
import math

import numpy as np

LEFT, RIGHT = 0, 1
SIDE = ("l_", "r_")

# Defaults: a slow walk. See `Gait` for the meaning of each entry.
WALK = dict(
    swing_time=0.30,                    # s in the swing state before reaching for the ground
    swing_hip=0.45, swing_knee=1.10, swing_ankle=0.20,      # swing state targets (rad)
    reach_hip=-0.05, reach_knee=0.05, reach_ankle=0.10,     # strike state targets
    stance_knee=0.05, stance_ankle=0.0,
    lean=0.02,                          # torso pitch target, forward positive
    cd=0.5, cv=0.2,                     # sagittal foot placement feedback
    cd_side=0.5, cv_side=0.2,           # lateral foot placement feedback
    kp_torso=900.0, kd_torso=90.0, kp_swing=350.0, kd_swing=30.0,
    arm=0.5, speed=0.0, kv_speed=0.0,   # arm swing gain; target speed and its gain on lean
    push=0.0,                           # extra ankle push-off of the stance leg late in the step (rad)
    push_knee=0.05,                     # stance knee target late in the step (less = push the body up)
    reach_time=0.6,                     # s to wait for the foot to strike; shorter gives a flight phase
)


# A kick is a modified step: the swing leg winds back, then whips through. The
# knee stays bent until the thigh has come forward to `knee_at`, or the foot
# would scuff the turf before it reaches the ball.
KICK = dict(back_time=0.14, hit_time=0.20, back_hip=-0.5, back_knee=1.6,
            hit_hip=1.0, hit_knee=0.05, hit_ankle=-0.35, gain=3.0, knee_at=0.1)


class Gait:
    def __init__(self, model, prefix="", params=None, first=LEFT):
        self.p = dict(WALK, **(params or {}))
        m, self.prefix = model, prefix
        self.pelvis = m.body(prefix + "pelvis").id
        self.root_q = m.joint(prefix + "root").qposadr[0]
        self.root_v = m.joint(prefix + "root").dofadr[0]
        self.foot = [m.body(prefix + s + "foot").id for s in SIDE]
        turf = m.geom("turf").id
        self.sole = [{m.geom(prefix + s + g).id for g in ("foot", "toes")} for s in SIDE]
        self.turf = turf
        self.q, self.v, self.a, self.kp, self.kv = {}, {}, {}, {}, {}
        for i in range(m.nu):
            name = m.actuator(i).name
            if not name.startswith(prefix):
                continue
            j = m.actuator_trnid[i, 0]
            if not m.joint(j).name.startswith(prefix):
                continue
            n = name[len(prefix):]
            self.q[n], self.v[n], self.a[n] = m.jnt_qposadr[j], m.jnt_dofadr[j], i
            self.kp[n], self.kv[n] = m.actuator_gainprm[i, 0], -m.actuator_biasprm[i, 2]
        self.stance, self.state, self.t = first, 0, 0.0       # state 0 swing, 1 reach
        self.last_com = None
        self.steps = 0
        self.heading = None             # rad; None = keep whatever the pelvis faces
        self.kick_leg = None            # LEFT or RIGHT: kick with that leg on its next swing
        self.kick = dict(KICK)
        self.kicking, self.kicks = False, 0
        self.active = True

    # --- helpers ---------------------------------------------------------
    def _torque(self, d, name, tau):
        """Ask the position actuator for a torque (it still clips at its peak)."""
        q, qd = d.qpos[self.q[name]], d.qvel[self.v[name]]
        d.ctrl[self.a[name]] = q + (tau + self.kv[name] * qd) / self.kp[name]

    def _touching(self, d, side):
        sole = self.sole[side]
        for c in d.contact[:d.ncon]:
            g1, g2 = c.geom
            if (g1 == self.turf and g2 in sole) or (g2 == self.turf and g1 in sole):
                return True
        return False

    # --- one control step ---------------------------------------------------
    def __call__(self, m, d):
        if not self.active:
            return
        p, dt = self.p, m.opt.timestep
        R = d.xmat[self.pelvis].reshape(3, 3)
        yaw = math.atan2(R[1, 0], R[0, 0])
        fx, fy = math.cos(yaw), math.sin(yaw)                  # forward; left is (-fy, fx)
        up = R[:, 2]
        pitch = math.atan2(up[0] * fx + up[1] * fy, up[2])     # forward lean
        roll = math.atan2(up[0] * fy - up[1] * fx, up[2])      # about the forward axis
        w = R @ d.qvel[self.root_v + 3:self.root_v + 6]
        pitch_rate = -w[0] * fy + w[1] * fx
        roll_rate = w[0] * fx + w[1] * fy
        yaw_rate = w[2]

        com = d.subtree_com[self.pelvis]
        if self.last_com is None:
            vel = (0.0, 0.0)
        else:
            vel = ((com[0] - self.last_com[0]) / dt, (com[1] - self.last_com[1]) / dt)
        self.last_com = (com[0], com[1])
        st, sw = self.stance, 1 - self.stance
        ankle = d.xpos[self.foot[st]]
        ex, ey = com[0] - ankle[0], com[1] - ankle[1]
        d_fwd, d_side = ex * fx + ey * fy, -ex * fy + ey * fx
        v_fwd, v_side = vel[0] * fx + vel[1] * fy, -vel[0] * fy + vel[1] * fx
        self.v_fwd = v_fwd

        # state machine
        self.t += dt
        k = self.kick
        swing_time = k["back_time"] + k["hit_time"] if self.kicking else p["swing_time"]
        if self.state == 0 and self.t >= swing_time:
            self.state, self.t = 1, 0.0
            if self.kicking:
                self.kicking, self.kicks = False, self.kicks + 1
        elif self.state == 1 and (self._touching(d, sw) or self.t > p["reach_time"]):
            self.stance, self.state, self.t = sw, 0, 0.0
            self.steps += 1
            st, sw = self.stance, 1 - self.stance
            if self.kick_leg == sw:
                self.kicking, self.kick_leg = True, None
            ankle = d.xpos[self.foot[st]]
            ex, ey = com[0] - ankle[0], com[1] - ankle[1]
            d_fwd, d_side = ex * fx + ey * fy, -ex * fy + ey * fx
        S, W = SIDE[st], SIDE[sw]
        swing = self.state == 0
        hip0 = p["swing_hip"] if swing else p["reach_hip"]
        knee = p["swing_knee"] if swing else p["reach_knee"]
        ank = p["swing_ankle"] if swing else p["reach_ankle"]

        # sagittal: swing thigh in world axes with foot placement feedback
        beta = d.qpos[self.q[W + "hip_y"]] - pitch
        beta_rate = d.qvel[self.v[W + "hip_y"]] - pitch_rate
        # Below the target speed the foot lands less far ahead, so the body
        # tips forward and speeds up; above it, the foot reaches out and brakes.
        beta_d = hip0 + p["cd"] * d_fwd + p["cv"] * (v_fwd - p["speed"])
        gain = 1.0
        if self.kicking:
            back = self.t < k["back_time"]
            beta_d = k["back_hip"] if back else k["hit_hip"]
            knee = k["back_knee"] if back or beta < k["knee_at"] else k["hit_knee"]
            ank, gain = k["hit_ankle"], (1.0 if back else k["gain"])
        t_sw = gain * p["kp_swing"] * (beta_d - beta) - p["kd_swing"] * beta_rate
        lean = p["lean"] + p["kv_speed"] * (p["speed"] - v_fwd)
        m_torso = p["kp_torso"] * (lean - pitch) - p["kd_torso"] * pitch_rate
        self._torque(d, W + "hip_y", t_sw)
        self._torque(d, S + "hip_y", m_torso - t_sw)

        # lateral: same idea about the forward axis
        a = roll - d.qpos[self.q[W + "hip_x"]]
        a_rate = roll_rate - d.qvel[self.v[W + "hip_x"]]
        a_d = p["cd_side"] * d_side + p["cv_side"] * v_side
        t_sw_x = -(p["kp_swing"] * (a_d - a) - p["kd_swing"] * a_rate)
        m_roll = p["kp_torso"] * (0.0 - roll) - p["kd_torso"] * roll_rate
        self._torque(d, W + "hip_x", t_sw_x)
        self._torque(d, S + "hip_x", m_roll - t_sw_x)

        # yaw: the stance hip turns the pelvis towards the heading
        c = d.ctrl
        turn = 0.0
        if self.heading is not None:
            err = (self.heading - yaw + math.pi) % (2 * math.pi) - math.pi
            turn = max(-0.35, min(0.35, 1.5 * err - 0.2 * yaw_rate))
        c[self.a[S + "hip_z"]] = -turn
        c[self.a[W + "hip_z"]] = 0.0

        c[self.a[W + "knee"]] = knee
        c[self.a[W + "ankle_y"]] = ank
        c[self.a[S + "knee"]] = p["stance_knee"] if swing else p["push_knee"]
        c[self.a[S + "ankle_y"]] = p["stance_ankle"] - (0.0 if swing else p["push"])
        for s in SIDE:
            c[self.a[s + "ankle_x"]] = 0.0
            c[self.a[s + "toe"]] = 0.0
        # arms swing against the legs
        c[self.a["l_shoulder_y"]] = p["arm"] * d.qpos[self.q["r_hip_y"]]
        c[self.a["r_shoulder_y"]] = p["arm"] * d.qpos[self.q["l_hip_y"]]
        c[self.a["l_shoulder_x"]], c[self.a["r_shoulder_x"]] = 0.10, -0.10
        c[self.a["l_elbow"]] = c[self.a["r_elbow"]] = 0.6
