"""Motor skills on top of `Gait`: go to a point, turn, kick the ball at a target.

No tactics here. A player is told what to do (`go_to`, `kick_to`, `stand`) and
works out headings, speeds and when to swing the leg. It reads positions from
the simulation and acts only through the gait controller, i.e. joint torques.

The tuned numbers live in `gaits.json` (found by automatic search, see
`tune_gait.py`): one parameter set per speed and one kick.
"""
import json
import math
from pathlib import Path

import numpy as np

from .gait import LEFT, RIGHT, Gait

DATA = json.loads((Path(__file__).with_name("gaits.json")).read_text())
SPEEDS = sorted((float(v), p) for v, p in DATA["gaits"].items())    # (m/s, parameters)
# Leg swing, plus where the ball must be when the swing is ordered: bx ahead of
# the pelvis (give or take tol_x) and by to the side (give or take tol_y), while
# the player shuffles forward with the `creep` setting.
KICK = DATA["kick"]
ACCEL, BRAKE = 1.0, 0.8                 # m/s2, how fast the commanded speed may rise and fall
SLOWING = 0.3                           # m/s2, what the body really manages when asked to stop
SHUFFLE = 0.7                           # m/s, below this the player shuffles on the stopping gait
TURN_RATE = 1.6                         # rad/s, how fast the commanded heading may turn


def gait_for(speed, table=None):
    """Parameters for a speed: blend of the two tuned sets around it."""
    table = table or SPEEDS
    if speed <= table[0][0]:
        return dict(table[0][1])
    for (v0, p0), (v1, p1) in zip(table, table[1:]):
        if speed <= v1:
            k = (speed - v0) / (v1 - v0)
            return {n: p0[n] + k * (p1[n] - p0[n]) for n in p0}
    return dict(table[-1][1])


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


class Player:
    def __init__(self, world, prefix, first=LEFT):
        self.world, self.prefix = world, prefix
        self.gait = Gait(world.model, prefix, gait_for(0.0), first)
        self.kick = dict(KICK)
        self.gait.kick.update({k: v for k, v in KICK.items() if k in self.gait.kick})
        self._phase, self._leg, self._round = "stage", None, 0.0
        self.pelvis = world.model.body(prefix + "pelvis").id
        self.task, self.arg = "stand", None
        self.speed = 0.0
        self.max_speed = SPEEDS[-1][0]
        self.note = ""                  # what the player is doing, for the lab overlay
        self._kicks = 0
        world.controllers.append(self)

    # --- orders ------------------------------------------------------------
    def stand(self, facing=None):
        self.task, self.arg = "stand", facing

    def go_to(self, point, speed=None):
        self.task, self.arg = "go", (np.array(point[:2], dtype=float), speed)

    def kick_to(self, target):
        self.task, self.arg = "kick", np.array(target[:2], dtype=float)
        self._kicks = self.gait.kicks
        self._phase, self._leg = "stage", None

    @property
    def busy(self):
        return self.task != "stand"

    # --- state -------------------------------------------------------------
    @property
    def pos(self):
        return self.world.data.xpos[self.pelvis][:2].copy()

    @property
    def yaw(self):
        R = self.world.data.xmat[self.pelvis]
        return math.atan2(R[3], R[0])

    @property
    def fallen(self):
        return self.world.data.xpos[self.pelvis][2] < 0.6

    def _set_speed(self, v, creep=0.0):
        """Pick the gait for a speed. `creep` shuffles forward on the stopping gait."""
        v = max(0.0, min(self.max_speed, v))
        # Speed changes are ramped: a sudden change of gait can trip the player.
        dt = self.world.model.opt.timestep
        self.speed += max(-BRAKE * dt, min(ACCEL * dt, v - self.speed))
        if self.speed < SHUFFLE:
            # Very slow: the blend towards the walk does not get going, so the
            # stopping gait is asked to drift forward instead.
            p = gait_for(0.0)
            p["speed"] = max(creep, min(0.4, 0.6 * self.speed))
        else:
            p = gait_for(self.speed)
        self.gait.p = dict(self.gait.p, **p)

    def _face(self, want):
        """Turn the commanded heading towards `want` at a limited rate."""
        g = self.gait
        if g.heading is None:
            g.heading = self.yaw
        step = TURN_RATE * self.world.model.opt.timestep
        g.heading += max(-step, min(step, _wrap(want - g.heading)))

    def _steer(self, point, speed, stop=0.15):
        """Head for a point. Returns the distance left."""
        d = point - self.pos
        dist = float(np.hypot(*d))
        if dist < stop:
            self._set_speed(0.0)
            return dist
        want = math.atan2(d[1], d[0])
        off = abs(_wrap(want - self.yaw))
        self._face(want)
        # Turn on the spot first; slow down on arrival.
        v = 0.0 if off > 0.6 else min(speed, 0.15 + math.sqrt(2 * SLOWING * max(0.0, dist - stop - 0.3))) * (1.0 - off / 0.8)
        self._set_speed(v)
        return dist

    # --- one control step --------------------------------------------------
    def __call__(self, m, d):
        if self.task == "stand":
            self._set_speed(0.0)
            if self.arg is not None:
                self._face(self.arg)
            self.note = "espera"
        elif self.task == "go":
            point, speed = self.arg
            self.note = "va"
            if self._steer(point, speed or self.max_speed) < 0.15:
                self.stand(self.gait.heading)
        elif self.task == "kick":
            self._kick(d)
        self.gait(m, d)

    def _kick(self, d):
        w, g, K = self.world, self.gait, self.kick
        if g.kicks > self._kicks:                           # the leg has swung
            self.stand(g.heading)
            return
        if g.kicking:
            self.note = "patea"
            return
        g.kick_leg = None
        ball = w.ball_pos[:2]
        if float(np.hypot(*w.ball_vel[:2])) > 1.0:          # wait for it, facing it
            self.note = "espera la pelota"
            self._set_speed(0.0)
            to = ball - self.pos
            self._face(math.atan2(to[1], to[0]))
            self._phase = "stage"
            return
        u = self.arg - ball
        u = u / (np.hypot(*u) + 1e-9)
        n = np.array([-u[1], u[0]])                         # left of the kick line
        aim = math.atan2(u[1], u[0])
        rel = self.pos - ball
        behind, side = -float(rel @ u), float(rel @ n)      # player relative to the ball
        if self._leg is None or (self._phase == "stage" and abs(side) > 0.25):
            self._leg = RIGHT if side >= 0 else LEFT        # ball on that foot's side
        by = K["by"] if self._leg == RIGHT else -K["by"]
        err_side = side + by                                # + = too far left
        gap = behind - K["bx"]                              # distance still to walk
        off = abs(_wrap(aim - self.yaw))
        if self._phase == "stage":                          # get behind the ball, on the kick line
            self.note = "se acomoda"
            spot = ball - u * (K["bx"] + 0.8) - n * by
            if behind < 0.3 and abs(side) < 0.6:
                self._round = 1.0 if side >= 0 else -1.0
            elif behind > 0.8 or abs(side) > 0.85:
                self._round = 0.0
            if self._round:                                 # the ball is in the way: go round it
                self._steer(ball + n * self._round - u * 0.9, 1.4, stop=0.0)
            elif self._steer(spot, 1.4 if behind < 4.0 else self.max_speed, stop=0.2) < 0.2:
                self._phase = "turn"
        elif self._phase == "turn":                         # face the target
            self.note = "apunta"
            self._set_speed(0.0)
            self._face(aim)
            if off < 0.15 and self.speed < 0.05:
                self._phase = "creep"
            if abs(err_side) > 0.45 or not 0.15 < gap < 1.5:
                self._phase = "stage"
        else:                                               # shuffle up to the ball and swing
            self.note = "llega a la pelota"
            self._face(aim - max(-0.45, min(0.45, 3.0 * err_side)))
            self._set_speed(0.0, creep=K["creep"])
            # The gait starts the swing when that leg next leaves the ground, so the
            # order stands only while the ball is where the swing will find it.
            ok = abs(gap) < K["tol_x"] and abs(err_side) < K["tol_y"] and off < 0.3
            g.kick_leg = self._leg if ok else None
            if gap < -K["tol_x"] - 0.05 or abs(err_side) > 0.4:
                self._phase = "stage"                       # walked past it or drifted: go round
