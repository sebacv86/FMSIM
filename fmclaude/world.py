"""Scene builder and stepper. Pitch: x along the length, y across, z up."""
import math
import re

import mujoco
import numpy as np

from . import ball as B
from . import humanoid

# Law 1: the lines belong to the areas they bound, so every distance is taken
# to the OUTER edge of its line. The pitch is 105 x 68 m including the lines.
# Goalposts are as wide as the goal line and stand on it.
LENGTH, WIDTH = 105.0, 68.0
LINE_W = 0.12
GOAL_W, GOAL_H, POST_R, NET_DEPTH = 7.32, 2.44, LINE_W / 2, 2.0
# Side and top net walls start this far behind the goal line: a ball that
# touches their front edge has already crossed the line entirely.
NET_SETBACK = 0.23


def contact_params(restitution):
    """MuJoCo (stiffness, damping) for the ball against a rigid surface."""
    k = B.STIFFNESS / B.MASS
    ln = math.log(restitution)
    zeta = -ln / math.sqrt(math.pi**2 + ln**2)
    return k, 2.0 * zeta * math.sqrt(k)


# Damping targets tuned so the drop tests land inside the FIFA ranges.
E_TURF, E_POST, E_BODY = 0.60, 0.87, 0.62
MU_BODY = 0.6
MU_TURF, ROLLING = 1.0, 0.006


def _solref(e):
    k, b = contact_params(e)
    return f"{-k:.1f} {-b:.3f}"


# Tangential part of the contact: grips within ~1 ms instead of the slow
# default, so friction (not the solver) limits how the ball picks up spin.
GRIP = 'solreffriction="0.002 1"'
BOOT = 'condim="3" solref="0.004 1" friction="1 1"'     # boots of driven players on the turf


def _line(x, y, hx, hy, yaw=0.0):
    return (f'<geom class="paint" type="box" pos="{x:.3f} {y:.3f} 0.003" '
            f'size="{hx:.3f} {hy:.3f} 0.002" euler="0 0 {yaw:.3f}" rgba="1 1 1 1"/>')


def _arc(cx, cy, r, a0, a1, n):
    out, step = [], (a1 - a0) / n
    for i in range(n):
        a = math.radians(a0 + (i + 0.5) * step)
        out.append(_line(cx + r * math.cos(a), cy + r * math.sin(a), 0.06,
                         r * math.radians(step) / 2 + 0.02, math.degrees(a)))
    return out


def _pitch():
    L, W, t = LENGTH / 2, WIDTH / 2, LINE_W / 2
    g = [f'<geom name="turf" type="plane" size="{L + 8} {W + 8} 1" rgba="0.23 0.48 0.2 1" '
         f'friction="1.1 0.005 0.0001" solref="0.006 1" solimp="0.95 0.99 0.002" '
         f'contype="1" conaffinity="1"/>']
    n = 18
    for i in range(0, n, 2):                        # mowing stripes
        w = LENGTH / n
        g.append(f'<geom class="paint" type="box" pos="{-L + (i + 0.5) * w:.3f} 0 0.0005" '
                 f'size="{w / 2:.3f} {W} 0.0005" rgba="0.27 0.55 0.23 1"/>')
    g += [_line(0, s * (W - t), L, t) for s in (1, -1)] + [_line(0, 0, t, W)]
    g += _arc(0, 0, 9.15 - t, 0, 360, 48) + [_line(0, 0, 0.11, 0.11)]
    arc = math.degrees(math.acos(5.5 / 9.15))
    for s in (1, -1):
        g.append(_line(s * (L - t), 0, t, W))
        for depth, half in ((16.5, 20.16), (5.5, 9.16)):
            g.append(_line(s * (L - depth + t), 0, t, half))
            g += [_line(s * (L - depth / 2), q * (half - t), depth / 2, t) for q in (1, -1)]
        g.append(_line(s * (L - 11), 0, 0.11, 0.11))
        base = 180 if s > 0 else 0
        g += _arc(s * (L - 11), 0, 9.15 - t, base - arc, base + arc, 14)
        for q in (1, -1):
            a = {(1, 1): 180, (1, -1): 90, (-1, 1): 270, (-1, -1): 0}[(s, q)]
            g += _arc(s * L, q * W, 1.0 - t, a + 6, a + 84, 5)    # stops at the inner edge of the lines
    return "".join(g)


def _goals():
    g, net, pairs = [], [], []
    hw, zb = GOAL_W / 2 + POST_R, GOAL_H + POST_R
    for s, n in ((1, "e"), (-1, "w")):
        x = s * (LENGTH / 2 - POST_R)                # post axis: centre of the goal line
        for nm, ft in ((f"{n}_post_l", f"{x} {hw} 0 {x} {hw} {zb}"),
                       (f"{n}_post_r", f"{x} {-hw} 0 {x} {-hw} {zb}"),
                       (f"{n}_bar", f"{x} {-hw} {zb} {x} {hw} {zb}")):
            g.append(f'<geom name="{nm}" type="capsule" fromto="{ft}" size="{POST_R}" '
                     f'rgba="0.97 0.97 0.97 1" contype="1" conaffinity="1"/>')
            pairs.append(f'<pair geom1="ball" geom2="{nm}" solref="{_solref(E_POST)}" '
                         f'solimp="0.99 0.99 0.001" {GRIP} friction="0.5 0.5 0.002 0.0002 0.0002"/>')
        # Net collision walls sit outside the net line, so nothing shows through.
        T, D = 0.3, NET_DEPTH
        xb = x + s * D
        front = s * (LENGTH / 2 + NET_SETBACK)
        xm, hx = (front + xb) / 2, abs(xb - front) / 2
        for nm, p, z in ((f"{n}_net_back", (xb + s * T, 0, zb / 2), (T, hw, zb / 2)),
                         (f"{n}_net_l", (xm, hw + T, zb / 2), (hx, T, zb / 2)),
                         (f"{n}_net_r", (xm, -hw - T, zb / 2), (hx, T, zb / 2)),
                         (f"{n}_net_top", (xm, 0, zb + T), (hx, hw, T))):
            net.append(f'<geom name="{nm}" type="box" pos="{p[0]} {p[1]} {p[2]}" '
                       f'size="{z[0]} {z[1]} {z[2]}" rgba="0 0 0 0" contype="1" conaffinity="1" '
                       f'solref="0.01 4"/>')
            pairs.append(f'<pair geom1="ball" geom2="{nm}" solref="0.01 4" '
                         f'friction="0.6 0.6 0.01 0.001 0.001"/>')
        cord = lambda a, b: (f'<geom class="paint" type="capsule" size="0.006" '
                             f'fromto="{a[0]} {a[1]} {a[2]} {b[0]} {b[1]} {b[2]}" rgba="0.9 0.9 0.9 0.6"/>')
        for i in range(17):
            y = -hw + 2 * hw * i / 16
            net += [cord((xb, y, 0), (xb, y, zb)), cord((x, y, zb), (xb, y, zb))]
        for i in range(1, 7):
            z = zb * i / 6
            net += [cord((xb, -hw, z), (xb, hw, z))]
            net += [cord((x, q * hw, z), (xb, q * hw, z)) for q in (1, -1)]
        for i in range(1, 5):
            xx = x + s * D * i / 5
            net += [cord((xx, q * hw, 0), (xx, q * hw, zb)) for q in (1, -1)] + [cord((xx, -hw, zb), (xx, hw, zb))]
    return "".join(g + net), "".join(pairs)


def _ball():
    phi = (1 + 5**0.5) / 2
    spots = []
    for a in (-1, 1):
        for b in (-phi, phi):
            for v in ((0, a, b), (a, b, 0), (b, 0, a)):
                u = np.array(v) / math.sqrt(1 + phi**2)
                c = u * (B.RADIUS - 0.0035)
                spots.append(f'<geom class="paint" type="ellipsoid" size="0.034 0.034 0.0055" mass="0" '
                             f'pos="{c[0]} {c[1]} {c[2]}" zaxis="{u[0]} {u[1]} {u[2]}" rgba="0.08 0.08 0.1 1"/>')
    I = B.INERTIA
    return f'''<body name="ball" pos="0 0 {B.RADIUS}">
 <freejoint name="ball"/><inertial pos="0 0 0" mass="{B.MASS}" diaginertia="{I} {I} {I}"/>
 <geom name="ball" type="sphere" size="{B.RADIUS}" rgba="0.97 0.97 0.97 1" priority="1" condim="6"
  contype="1" conaffinity="1" solref="{_solref(E_BODY)}" solimp="0.99 0.99 0.001" friction="0.6 0.003 0.0003"/>
 {"".join(spots)}</body>'''


def _striker():
    """Mechanical boot: a 2.5 kg boot-shaped mass that slides along x."""
    return '''<body name="striker" pos="0 0 -5" gravcomp="1">
 <freejoint name="striker"/><inertial pos="0 0 0" mass="2.5" diaginertia="5 5 5"/>
 <geom name="striker" class="boot" type="capsule" fromto="0 -0.09 0 0 0.09 0" size="0.045"/></body>'''


def build_xml(players=(), timestep=0.001, striker=True):
    bodies, acts, excl = [], [], []
    for p in players:
        b, a, e = humanoid.build(**{k: v for k, v in p.items() if k != "team"})
        bodies.append(b), acts.append(a), excl.append(e)
    goals, pairs = _goals()
    turf = (f'<pair geom1="ball" geom2="turf" condim="6" solref="{_solref(E_TURF)}" solimp="0.99 0.99 0.001" '
            f'{GRIP} friction="{MU_TURF} {MU_TURF} 0.004 {ROLLING} {ROLLING}"/>')
    # Driven players: the boots grip the turf, so a planted foot stays planted.
    turf += "".join(f'<pair geom1="{p.get("prefix", "")}{g}" geom2="turf" {BOOT}/>'
                    for p in players if p.get("driven") for g in ("l_foot", "l_toes", "r_foot", "r_toes"))
    touch = "".join(
        f'<pair geom1="ball" geom2="{g}" condim="6" solref="{_solref(E_BODY)}" solimp="0.99 0.99 0.001" '
        f'{GRIP} friction="{MU_BODY} {MU_BODY} 0.003 0.0003 0.0003"/>'
        for g in re.findall(r'<geom name="([^"]+)"', "".join(bodies)) + (["striker"] if striker else []))
    st = _striker() if striker else ""
    hide = '<exclude body1="world" body2="striker"/>' if striker else ""
    return f'''<mujoco model="football">
<option timestep="{timestep}" integrator="implicitfast" cone="elliptic" impratio="3" gravity="0 0 -9.81"/>
<size memory="256M"/>
<visual><global offwidth="1920" offheight="1080" fovy="45"/><quality shadowsize="4096"/>
 <headlight ambient="0.35 0.35 0.35" diffuse="0.35 0.35 0.35" specular="0 0 0"/>
 <map znear="0.002" zfar="3" shadowclip="0.25"/></visual>
<statistic extent="60" center="0 0 1"/>
<default>
 <default class="paint"><geom contype="0" conaffinity="0" group="1"/></default>
 <!-- the 1 cm margin acts as skin and kit: bodies start pushing before they touch -->
 <default class="flesh"><geom friction="0.6 0.005 0.0001" solref="0.002 1" solimp="0.98 0.995 0.001" margin="0.01"/></default>
 <default class="boot"><geom friction="1.1 0.005 0.0001" solref="0.002 1" solimp="0.98 0.995 0.001" margin="0.005" rgba="0.1 0.1 0.12 1"/></default>
</default>
<asset><texture type="skybox" builtin="gradient" rgb1="0.55 0.75 0.95" rgb2="0.85 0.92 1" width="256" height="1536"/></asset>
<worldbody><light name="sun" directional="true" pos="0 0 40" dir="0.35 0.25 -1" diffuse="0.6 0.6 0.55" castshadow="true"/>
{_pitch()}{goals}{_ball()}{st}{"".join(bodies)}</worldbody>
<contact>{turf}{pairs}{touch}{hide}{"".join(excl)}</contact>
<actuator>{"".join(acts)}</actuator></mujoco>'''


class World:
    """Owns the MuJoCo model. The ball only ever receives forces."""

    def __init__(self, players=(), timestep=0.001, wind=(0, 0, 0), striker=True, air=True, threads=0):
        self.model = mujoco.MjModel.from_xml_string(build_xml(players, timestep, striker))
        self.data = mujoco.MjData(self.model)
        self.use_threads(threads)
        self.wind, self.air, self.controllers = wind, air, []
        # Driven players: which player each boot belongs to, for `boot_grip`.
        driven = [p.get("prefix", "") for p in players if p.get("driven")]
        m = self.model
        self._boot_of = np.full(m.ngeom, -1)
        for i, prefix in enumerate(driven):
            for g in ("l_foot", "l_toes", "r_foot", "r_toes"):
                self._boot_of[m.geom(prefix + g).id] = i
        self._driven = {prefix: i for i, prefix in enumerate(driven)}
        self._turf = m.geom("turf").id if driven else -1
        self._grip = (-1.0, None)
        # Who is who, for the referee: player prefix -> team. The mechanical
        # boot belongs to whichever team an experiment assigns to it.
        self.teams = {p.get("prefix", ""): p.get("team") for p in players}
        self.striker_team = None
        m = self.model
        self.ball_id = m.body("ball").id
        self.bq = m.joint("ball").qposadr[0]
        self.bv = m.joint("ball").dofadr[0]
        self.striker = striker
        if striker:
            self.sq, self.sv = m.joint("striker").qposadr[0], m.joint("striker").dofadr[0]
        for p in players:
            if p.get("driven"):
                self.data.qpos[m.joint(p.get("prefix", "") + "root_yaw").qposadr[0]] = math.radians(p.get("yaw", 0.0))
        mujoco.mj_forward(m, self.data)

    def use_threads(self, n):
        """Let MuJoCo spread each step over n worker threads (0 = single thread).

        Players that do not touch are solved independently, so this changes
        speed only: results are bit-identical to the single-thread run.
        """
        if n:
            mujoco.mju_threadpool(self.data, n)

    # --- set-up only: initial conditions of an experiment ---------------
    def place_ball(self, pos, vel=(0, 0, 0), spin=(0, 0, 0)):
        d = self.data
        d.qpos[self.bq:self.bq + 7] = [*pos, 1, 0, 0, 0]
        d.qvel[self.bv:self.bv + 6] = [*vel, *spin]
        mujoco.mj_forward(self.model, d)

    def aim_striker(self, speed, pitch_deg=12.0, low=0.03, yaw_deg=0.0, face_deg=0.0):
        """Boot moving along (yaw, pitch) that meets the ball `low` m below centre.

        face_deg turns the boot relative to its path: the glancing contact is
        what produces side spin, as in a real curled shot.
        """
        d, p = self.data, math.radians(pitch_deg)
        y = math.radians(yaw_deg)
        u = np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)])
        h = (y + math.radians(face_deg)) / 2
        target = self.ball_pos + np.array([0, 0, -low])
        d.qpos[self.sq:self.sq + 7] = [*(target - u * 0.45), math.cos(h), 0, 0, math.sin(h)]
        d.qvel[self.sv:self.sv + 6] = [*(u * speed), 0, 0, 0]
        mujoco.mj_forward(self.model, d)

    # --------------------------------------------------------------------
    @property
    def ball_pos(self):
        return self.data.qpos[self.bq:self.bq + 3].copy()

    @property
    def ball_vel(self):
        return self.data.qvel[self.bv:self.bv + 3].copy()

    @property
    def ball_spin(self):
        """Angular velocity in world axes (rad/s)."""
        return self.data.xmat[self.ball_id].reshape(3, 3) @ self.data.qvel[self.bv + 3:self.bv + 6]

    def boot_grip(self, prefix):
        """Horizontal force (x, y) of the turf on the boots of driven player `prefix`.

        Read from the contacts of the last step, once for all players.
        """
        d = self.data
        if self._grip[0] != d.time:
            out = np.zeros((len(self._driven), 2))
            if d.ncon:
                c = d.contact
                who = np.where(c.geom1 == self._turf, self._boot_of[c.geom2], -1)
                i = np.flatnonzero((who >= 0) & (c.dim >= 3) & (c.efc_address >= 0))
                if len(i):
                    f = d.efc_force[c.efc_address[i][:, None] + np.arange(3)]     # normal, two tangents
                    fr = c.frame[i]
                    for k in (0, 1):
                        np.add.at(out[:, k], who[i], fr[:, k] * f[:, 0] + fr[:, 3 + k] * f[:, 1] + fr[:, 6 + k] * f[:, 2])
            self._grip = (d.time, out.tolist())
        return self._grip[1][self._driven[prefix]]

    def step(self, n=1):
        m, d = self.model, self.data
        for _ in range(n):
            f = d.xfrc_applied[self.ball_id]
            v = d.qvel[self.bv:self.bv + 3].tolist()
            g = B.grass_force(float(d.qpos[self.bq + 2]), v)
            if self.air:
                a, t = B.air_wrench(v, self.ball_spin.tolist(), self.wind)
                f[:] = [a[0] + g[0], a[1] + g[1], a[2], *t]
            else:
                f[:] = [*g, 0, 0, 0]
            for c in self.controllers:
                c(m, d)
            mujoco.mj_step(m, d)
        return d
