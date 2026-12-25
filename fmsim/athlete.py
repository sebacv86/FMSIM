"""Simplified player: the body is driven as a whole, the legs are animated.

What is physics and what is not (golden rule 3, as changed in version 0.5.0):

* The pelvis is pushed by four motors (x, y, z, yaw) that stand in for the
  push of the ground. Their forces are capped at what a footballer manages:
  sprint acceleration that fades with speed, braking, cornering, turning rate.
  The player cannot fall; falls are not modelled yet.
* Legs, arms and trunk are still real segments moved by their own joint
  motors, within the same peak torques as before. They follow a stepping
  pattern computed here (feet planted on the turf while they carry the body),
  so the boots do not slide. The boots rest on the turf without grip.
* The ball is untouched: a kick is the leg swinging into it. Ball speed comes
  out of that contact; `kick_to` only chooses how fast the foot travels.

Orders: `stand`, `go_to`, `kick_to`. No tactics here.
"""
import json
import math
from pathlib import Path

import numpy as np

from .humanoid import DRIVEN, MASS

LEFT, RIGHT = 0, 1
DATA = json.loads(Path(__file__).with_name("athlete.json").read_text())
LIMITS, KICK = DATA["limits"], DATA["kick"]

L = 0.43                    # thigh and shank length
AX, AZ = 0.15, 0.045        # ankle to toe joint: ahead, below
TOE_Z = 0.029               # toe joint height with the boot flat on the turf
HIP_Y, HIP_DROP = 0.09, 0.04
STAND_Z = 0.97              # pelvis height with straight legs
LEG = ("hip_x", "hip_z", "hip_y", "knee", "ankle_y", "ankle_x", "toe")
EVERY = 4                   # the controller thinks once every this many physics steps


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def leg_angles(tx, ty, tz, heel):
    """Joint angles that put the toe joint at (tx, ty, tz) from the hip, heel raised by `heel` rad."""
    c, s = math.cos(heel), math.sin(heel)
    ax, az = tx - AX * c + AZ * s, tz + AX * s + AZ * c
    roll = math.atan2(-ty, -az)
    zz = math.hypot(ty, az)
    d = _clip(math.hypot(ax, zz), 0.25, 2 * L - 0.004)
    knee = math.pi - math.acos(_clip(1 - d * d / (2 * L * L), -1, 1))
    hip = math.atan2(ax, zz) + math.acos(d / (2 * L))
    return roll, hip, knee, _clip(knee - hip - heel, -0.75, 0.42), heel


class Athlete:
    def __init__(self, world, prefix, top_speed=None):
        self.world, self.prefix = world, prefix
        m = world.model
        self.pelvis = m.body(prefix + "pelvis").id
        root = [m.joint(f"{prefix}root_{n}") for n in ("x", "y", "z", "yaw")]
        self.rq = [j.qposadr[0] for j in root]
        self.rv = [j.dofadr[0] for j in root]
        self.ra = [m.actuator(f"{prefix}root_{n}").id for n in ("x", "y", "z", "yaw")]
        self.z0 = m.body_pos[self.pelvis][2]
        self.legs = []
        for n in ("l_", "r_"):
            js = [m.joint(prefix + n + j) for j in LEG]
            self.legs.append(dict(q=[j.qposadr[0] for j in js], v=[j.dofadr[0] for j in js],
                                  a=[m.actuator(prefix + n + j).id for j in LEG], last=None,
                                  stance=True, J=None, yaw0=0.0, s=0.0, p0=None, h0=0.0, due=0))
        self.act = {n: m.actuator(prefix + n).id for n in (
            "lumbar_y", "lumbar_x", "thorax_z", "neck_z", "l_shoulder_y", "r_shoulder_y",
            "l_shoulder_x", "r_shoulder_x", "l_elbow", "r_elbow")}
        self.max_speed = top_speed or LIMITS["top_speed"]
        self.task, self.arg = "stand", None
        self.note = ""
        self.fallen = False                 # falls are not modelled
        self.phase = 0.0                    # stride clock, 0..1 per full stride
        self.yaw_ref = None
        self.kick = None                    # state of a kick in progress
        self.kicks = 0
        self._acc = np.zeros(2)
        self._n, self.dt = 0, EVERY * m.opt.timestep
        world.controllers.append(self)

    # --- orders ------------------------------------------------------------
    def stand(self, facing=None):
        self.task, self.arg = "stand", facing

    def go_to(self, point, speed=None, facing=None):
        self.task, self.arg = "go", (np.array(point[:2], dtype=float), speed, facing)

    def kick_to(self, target, speed=None, pace=1.3):
        """Kick the ball towards `target`. `speed` is the ball speed wanted (m/s);
        by default a pass that would roll `pace` times the distance."""
        self.task, self.arg = "kick", (np.array(target[:2], dtype=float), speed, pace)
        self._leg = None

    @property
    def busy(self):
        return self.task != "stand" or self.kick is not None

    # --- state -------------------------------------------------------------
    @property
    def pos(self):
        d = self.world.data
        return np.array([d.xpos[self.pelvis][0], d.xpos[self.pelvis][1]])

    @property
    def vel(self):
        d = self.world.data
        return np.array([d.qvel[self.rv[0]], d.qvel[self.rv[1]]])

    @property
    def yaw(self):
        return float(self.world.data.qpos[self.rq[3]])

    @property
    def speed(self):
        return float(np.hypot(*self.vel))

    # --- one control step --------------------------------------------------
    def __call__(self, m, d):
        self._n += 1
        if (self._n - 1) % EVERY:
            return                                  # motors hold their last orders
        want_v, face, hold = np.zeros(2), None, None
        if self.kick is not None:
            k = self.kick                           # lean into the ball over the planted foot
            hold = k["spot"] + k["u"] * KICK["step_in"] * min(1.0, k["t"] / KICK["back_time"])
            face = k["aim"]
            self.note = "patea"
        elif self.task == "stand":
            face, self.note = self.arg, "espera"
        elif self.task == "go":
            point, speed, face = self.arg
            self.note = "va"
            want_v, dist = self._towards(point, speed or self.max_speed)
            if dist < 0.06 and self.speed < 0.15:
                self.stand(face if face is not None else self.yaw_ref)
        elif self.task == "kick":
            want_v, face, hold = self._approach(d)
        self._drive(m, d, want_v, face, hold)
        self._animate(m, d)

    def _towards(self, point, speed, stop=0.0):
        to = point - self.pos
        dist = float(np.hypot(*to))
        if dist < 1e-6:
            return np.zeros(2), 0.0
        v = min(speed, math.sqrt(2 * 0.6 * LIMITS["brake"] * max(0.0, dist - stop)), 8.0 * dist)
        return to / dist * v, dist

    def _drive(self, m, d, want_v, face, hold):
        """Root motors: move like a body that pushes on the ground, within human limits."""
        Lm, dt = LIMITS, self.dt
        vel, sp, yaw = self.vel, self.speed, self.yaw
        if self.yaw_ref is None:
            self.yaw_ref = yaw
        fwd = np.array([math.cos(yaw), math.sin(yaw)])
        wsp = float(np.hypot(*want_v))
        if wsp > 1e-6:
            # Sideways and backwards are slower than forwards.
            along = float(want_v @ fwd) / wsp
            cap = self.max_speed * (Lm["back_factor"] + (1 - Lm["back_factor"]) * (0.5 + 0.5 * along) ** 2)
            if wsp > cap:
                want_v, wsp = want_v * cap / wsp, cap
        acc = (want_v - vel) / 0.12
        if hold is not None:                        # stand on a spot (plant for a kick)
            acc = 60.0 * (hold - self.pos) - 12.0 * vel
        if sp > 0.3:
            t = vel / sp
            n = np.array([-t[1], t[0]])
            a_t, a_n = float(acc @ t), float(acc @ n)
            a_t = _clip(a_t, -Lm["brake"], Lm["accel"] * max(0.0, 1 - sp / self.max_speed))
            a_n = _clip(a_n, -Lm["side"], Lm["side"])
            acc = t * a_t + n * a_n
        else:
            k = float(np.hypot(*acc))
            if k > Lm["accel"]:
                acc = acc * Lm["accel"] / k
        self._acc += (acc - self._acc) * min(1.0, dt / 0.05)        # for the lean of the trunk
        d.ctrl[self.ra[0]], d.ctrl[self.ra[1]] = MASS * acc[0], MASS * acc[1]
        # Facing: where asked, or along the run when moving fast.
        if face is None:
            face = math.atan2(vel[1], vel[0]) if sp > 0.5 else self.yaw_ref
        elif sp > 2.5 and wsp > 2.5:
            face = math.atan2(want_v[1], want_v[0])
        rate = Lm["turn_rate"] * (1 - 0.6 * min(1.0, sp / self.max_speed))
        self.yaw_ref += _clip(_wrap(face - self.yaw_ref), -rate * dt, rate * dt)
        d.ctrl[self.ra[3]] = _clip(2500 * _wrap(self.yaw_ref - yaw) - 110 * d.qvel[self.rv[3]], -500, 500)
        # Height: hips drop a little with speed and bob with every step.
        run = min(1.0, sp / 1.0)
        duty = self._duty(sp)
        bob = 0.03 * _clip((0.5 - duty) / 0.06, -0.6, 1.0) * run
        z_ref = STAND_Z - 0.03 - min(0.07, 0.012 * sp) - bob * math.cos(4 * math.pi * (self.phase - duty / 2))
        if self.kick is not None:
            z_ref = STAND_Z - 0.005
        z = d.qpos[self.rq[2]] + self.z0
        d.ctrl[self.ra[2]] = MASS * (9.81 + 500 * (z_ref - z) - 40 * d.qvel[self.rv[2]])

    @staticmethod
    def _duty(sp):
        """Share of a stride a foot spends on the ground: walking 0.6, sprinting 0.28."""
        return _clip(0.66 - 0.07 * sp, 0.28, 0.62)

    # --- legs, arms, trunk -------------------------------------------------
    def _animate(self, m, d):
        dt, yaw, sp = self.dt, self.yaw, self.speed
        c, s = math.cos(yaw), math.sin(yaw)
        px, py = d.xpos[self.pelvis][0], d.xpos[self.pelvis][1]
        hz = d.xpos[self.pelvis][2] - HIP_DROP
        vel = self.vel
        vl = np.array([c * vel[0] + s * vel[1], -s * vel[0] + c * vel[1]])     # velocity in body axes
        moving = sp > 0.25
        stride = 0.5 * (1.6 + 0.35 * sp)                # strides per second
        duty = self._duty(sp)
        t_st = duty / stride
        if moving:
            self.phase += stride * dt
        reach = math.sqrt(max(0.01, (2 * L - 0.02) ** 2 - (hz - TOE_Z - AZ) ** 2))
        lead = vl * t_st * 0.5
        k = float(np.hypot(*lead))
        if k > reach:
            lead *= reach / k
        side = HIP_Y - 0.05 * min(1.0, sp / 4.0)
        lift = _clip(0.05 + 0.05 * sp, 0.05, 0.38)
        kicking = self.kick["leg"] if self.kick else None
        for i, g in enumerate(self.legs):
            sy = HIP_Y if i == LEFT else -HIP_Y
            hx, hy = px - s * sy, py + c * sy                                  # hip in the world
            home = np.array([AX + lead[0], (side if i == LEFT else -side) - sy + lead[1]])
            if g["J"] is None:
                g["J"] = np.array([hx + c * home[0] - s * home[1], hy + s * home[0] + c * home[1]])
                g["yaw0"] = yaw
            if i == kicking:
                gain = self.kick["gain"]
                tgt = self._swing_kick(d, dt, hx, hy, c, s)
                if self.kick is not None:
                    g["stance"] = False
                self._leg_ctrl(d, g, leg_angles(*tgt, 0.0), 0.0, gain)
                continue
            if g["stance"]:
                rx, ry = g["J"][0] - hx, g["J"][1] - hy
                rel = np.array([c * rx + s * ry, -s * rx + c * ry])
                heel = _clip(-(rel[0] - 0.08) * 2.4, 0.0, 1.0)
                tz = TOE_Z - hz
                ca, sa = math.cos(heel), math.sin(heel)
                far = math.hypot(rel[0] - AX * ca + AZ * sa, rel[1], tz + AX * sa + AZ * ca) > 2 * L + 0.01
                other = self.legs[1 - i]
                turn = _wrap(g["yaw0"] - yaw)
                if kicking is not None:
                    go = False
                elif moving:
                    n = math.floor(self.phase + 0.5 * i)
                    go = (n >= g["due"] and (self.phase + 0.5 * i) % 1.0 >= duty) or far
                    if go:
                        g["due"] = n + 1
                else:
                    err = float(np.hypot(*(rel - home))) + 0.3 * abs(turn)
                    oerr = 0.0
                    if other["stance"] and other["J"] is not None:
                        o = other["J"] - np.array([px + s * sy, py - c * sy])
                        oerr = float(np.hypot(c * o[0] + s * o[1] - AX, -s * o[0] + c * o[1]))
                    go = other["stance"] and err > 0.09 and err >= oerr
                if go:
                    g["stance"], g["s"], g["p0"], g["h0"] = False, 0.0, rel, heel
                else:
                    self._leg_ctrl(d, g, leg_angles(rel[0], rel[1], tz, heel), _clip(turn, -0.5, 0.6))
                    continue
            # Swing: from where the foot left the turf to where it will land, moving
            # with the turf at both ends so it neither scuffs nor skates.
            t_sw = (1 - duty) / stride if moving else 0.28
            g["s"] = min(1.0, g["s"] + dt / t_sw)
            u = g["s"]
            mv = -0.4 * vl * t_sw
            h00, h10 = 2 * u**3 - 3 * u**2 + 1, u**3 - 2 * u**2 + u
            h01, h11 = -2 * u**3 + 3 * u**2, u**3 - u**2
            p = h00 * g["p0"] + h10 * mv + h01 * home + h11 * mv
            heel = g["h0"] * max(0.0, 1 - u / 0.5) + 0.5 * min(1.0, sp / 5.0) * math.sin(math.pi * u) ** 2
            up = lift * math.sin(math.pi * u) ** 1.5 if moving else 0.04 * math.sin(math.pi * u)
            self._leg_ctrl(d, g, leg_angles(p[0], p[1], TOE_Z + up - hz, heel), 0.0)
            if u >= 1.0:
                g["stance"], g["yaw0"] = True, yaw
                g["J"] = np.array([hx + c * home[0] - s * home[1], hy + s * home[0] + c * home[1]])
        self._upper(d, sp, vl, c, s)

    def _leg_ctrl(self, d, g, ang, turn, gain=1.0):
        """Send the leg to (roll, hip, knee, ankle, toe) with a firm but torque-limited pull."""
        roll, hip, knee, ankle, toe = ang
        want = (roll, turn, hip, knee, ankle, roll, toe)
        last = g["last"] or want
        for n, q, a, w, w0 in zip(LEG, g["q"], g["a"], want, last):
            kp, kd = DRIVEN[n]
            lead = kd / kp * _clip((w - w0) / self.dt, -30.0, 30.0)     # keeps up with a moving target
            d.ctrl[a] = w + lead if gain == 1.0 else d.qpos[q] + gain * (w - d.qpos[q]) + lead
        g["last"] = want

    def _upper(self, d, sp, vl, c, s):
        A, a = self.act, self._acc
        a_f, a_s = c * a[0] + s * a[1], -s * a[0] + c * a[1]
        run = min(1.0, sp / 4.0)
        d.ctrl[A["lumbar_y"]] = _clip(0.03 + 0.025 * sp + 0.035 * a_f, -0.25, 0.5)
        d.ctrl[A["lumbar_x"]] = _clip(-0.035 * a_s, -0.3, 0.3)
        w = math.sin(2 * math.pi * self.phase) * min(1.0, sp / 0.8)
        amp = 0.25 + 0.5 * run
        d.ctrl[A["l_shoulder_y"]] = amp * w - 0.1 * run          # left arm goes with the right leg
        d.ctrl[A["r_shoulder_y"]] = -amp * w - 0.1 * run
        d.ctrl[A["l_shoulder_x"]], d.ctrl[A["r_shoulder_x"]] = 0.12, -0.12
        d.ctrl[A["l_elbow"]] = 0.35 + 1.2 * run + 0.3 * run * w
        d.ctrl[A["r_elbow"]] = 0.35 + 1.2 * run - 0.3 * run * w
        d.ctrl[A["thorax_z"]] = 0.12 * w * (0.4 + run)
        ball = self.world.ball_pos[:2] - self.pos                  # eyes on the ball
        d.ctrl[A["neck_z"]] = _clip(_wrap(math.atan2(ball[1], ball[0]) - self.yaw), -1.0, 1.0)

    # --- kicking -----------------------------------------------------------
    def _approach(self, d):
        """Get behind the ball on the line to the target, then start the swing."""
        w, K = self.world, KICK
        target, power, pace = self.arg
        ball = w.ball_pos[:2]
        bsp = float(np.hypot(*w.ball_vel[:2]))
        u = target - ball
        dist = float(np.hypot(*u))
        u = u / (dist + 1e-9)
        n = np.array([-u[1], u[0]])
        aim = math.atan2(u[1], u[0])
        if bsp > 0.6:                               # moving ball: get in its way and wait
            self.note = "espera la pelota"
            bv = w.ball_vel[:2] / bsp
            rel = self.pos - ball
            ahead = float(rel @ bv)
            meet = ball + bv * max(ahead, 0.0) if ahead > -0.5 else self.pos
            v, _ = self._towards(meet, self.max_speed)
            return v, math.atan2(-bv[1], -bv[0]), None
        rel = self.pos - ball
        behind, side = -float(rel @ u), float(rel @ n)
        if self._leg is None:
            self._leg = RIGHT if side >= 0 else LEFT
        off = HIP_Y if self._leg == RIGHT else -HIP_Y      # pelvis this far left of the ball line
        spot = ball - u * K["stand_off"] + n * off
        self.note = "se acomoda"
        if behind < 0.25 and abs(side) < 0.55:              # ball in the way: go round it
            way = ball + n * (0.75 if side >= 0 else -0.75) - u * 0.3
            v, _ = self._towards(way, 2.5, stop=-0.5)
            return v, None, None
        to = spot - self.pos
        gap = float(np.hypot(*to))
        v, _ = self._towards(spot, self.max_speed if gap > 3 else 2.5 if gap > 0.7 else 0.6)
        if bsp < 0.1 and gap < 0.025 and self.speed < 0.1 and abs(_wrap(aim - self.yaw)) < 0.04 \
                and all(g["stance"] for g in self.legs):
            if power is None:
                power = roll_speed(pace * dist)
            self.kick = dict(leg=self._leg, t=0.0, spot=spot.copy(), aim=aim, gain=K["gain"], u=u,
                             ball=ball.copy(),
                             foot=_clip(foot_speed(power), 1.0, K["foot_max"]), x0=-K["back"])
            self.task = "stand"
            self.arg = aim
        return v, (aim if gap < 1.5 else None), None

    def _swing_kick(self, d, dt, hx, hy, c, s):
        """Toe-joint target of the kicking leg, in hip axes: back, through the ball, up."""
        k, K = self.kick, KICK
        b = k["ball"]                               # where the ball lay when the swing began
        k["xc"] = 0.0                               # path measured from the point of contact
        k["t"] += dt
        self._at = c * (b[0] - hx) + s * (b[1] - hy) - K["reach"]
        t, V = k["t"], k["foot"]
        t_hit = 2 * K["back"] / V                   # steady acceleration from rest to V at the ball
        t0 = K["back_time"]
        if t < t0:                                  # draw the leg back
            q = t / t0
            q = q * q * (3 - 2 * q)
            x = k["x0"] * q + (AX - self._at) * (1 - q)
            z = K["low"] + K["back_lift"] * q
        elif t < t0 + t_hit + K["through"] / V:     # swing through the ball
            tt = t - t0
            x = k["x0"] + 0.5 * V / t_hit * tt * tt if tt < t_hit else k["xc"] + V * (tt - t_hit)
            q = (k["xc"] - x) / K["back"]
            z = K["low"] + (K["back_lift"] * q * q if q > 0 else 1.2 * (x - k["xc"]) ** 2)
        else:                                       # bring it back down
            tt = t - t0 - t_hit - K["through"] / V
            q = min(1.0, tt / 0.3)
            q = q * q * (3 - 2 * q)
            x1 = k["xc"] + K["through"]
            x = x1 + (AX - self._at - x1) * q
            z = K["low"] + 1.2 * K["through"] ** 2 * (1 - q)
            if tt >= 0.3:
                self.kick, self.kicks = None, self.kicks + 1
                g = self.legs[k["leg"]]
                g["stance"], g["J"] = True, np.array([hx + c * AX, hy + s * AX])
                g["yaw0"] = self.yaw
        hz = d.xpos[self.pelvis][2] - HIP_DROP
        at = c * (b[0] - hx) + s * (b[1] - hy) - K["reach"]        # toe joint when the boot meets the ball
        return at + x, 0.0, TOE_Z + z - hz


def foot_speed(ball_speed):
    """Foot speed that sends the ball off at `ball_speed`, from the measured table."""
    t = KICK["table"]                               # [[foot speed, ball speed], ...]
    return float(np.interp(ball_speed, [r[1] for r in t], [r[0] for r in t]))


def roll_speed(dist):
    """Ball speed for a pass along the ground that arrives slowly, from the measured table."""
    t = KICK["roll"]                                # [[ball speed, distance rolled], ...]
    return float(np.interp(dist, [r[1] for r in t], [r[0] for r in t]))
