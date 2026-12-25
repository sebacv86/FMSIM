"""Automatic referee. It only READS the simulation: no forces, no state writes.

Call `update()` once after every physics step. It tracks who touched the ball
last (from real contacts), the clock, the score, and decides goal, throw-in,
corner kick and goal kick under Laws 9 and 10: the ball is out, or a goal is
scored, only when the WHOLE ball has passed over the outer edge of the line,
on the ground or in the air.

While the ball is dead the referee waits. Putting the ball back is not its
job: see `restart.place_dead_ball`, the single temporary exception to "the
ball only receives forces".

Not implemented yet, on purpose (they need players that move): fouls,
handball, cards, offside, and the restart rules that depend on them (wrong
taker, double touch, goal straight from a throw-in). `_offences` is their
place.
"""
from dataclasses import dataclass

import numpy as np

from . import ball as B
from .world import GOAL_H, GOAL_W, LENGTH, LINE_W, POST_R, WIDTH

LIVE, DEAD, READY, ENDED = "live", "dead", "ready", "ended"
# DEAD: stopped, ball not yet put back. READY: ball on its spot, waiting for
# the kick. LIVE: in play. ENDED: full time.

KICK_OFF, GOAL, THROW_IN, CORNER, GOAL_KICK = "kick_off", "goal", "throw_in", "corner", "goal_kick"
HALF_TIME, FULL_TIME = "half_time", "full_time"
TEXT = {KICK_OFF: "Saque inicial", GOAL: "GOL", THROW_IN: "Lateral", CORNER: "Corner",
        GOAL_KICK: "Saque de arco", HALF_TIME: "Fin del primer tiempo", FULL_TIME: "Final del partido"}

MOVED = 0.05        # m; a placed ball is in play once kicked and clearly moving


@dataclass(frozen=True)
class Touch:
    team: str           # None when the toucher has no team
    who: str            # player prefix, or "striker" for the mechanical boot
    time: float         # simulation time, s


@dataclass(frozen=True)
class Decision:
    kind: str
    clock: float        # match clock, s
    period: int
    team: str           # team that restarts (for GOAL: the team that scored)
    spot: tuple         # where the ball must be put back; None at full time
    restart: str        # how play resumes: KICK_OFF, THROW_IN, CORNER, GOAL_KICK
    last_touch: Touch
    ball: tuple         # ball centre when the decision was made

    def __str__(self):
        t = TEXT[self.kind]
        if self.kind in (HALF_TIME, FULL_TIME):
            return t
        return f"{t} para {self.team}" if self.team else t


class Referee:
    def __init__(self, world, teams=("A", "B"), half_seconds=45 * 60.0, kick_off=None, start_live=False):
        """`teams[0]` defends the west goal (-x) in the first half; ends swap at half time.

        start_live=True is for lab experiments that begin with the ball already
        in play. Otherwise the match waits for the first kick-off.
        """
        self.world, self.teams, self.half_seconds = world, tuple(teams), float(half_seconds)
        m = world.model
        self.ball_geom = m.geom("ball").id
        self.owner = self._owners(world)
        self.dt = m.opt.timestep
        self.score = {t: 0 for t in self.teams}
        self.period, self.clock, self.running = 1, 0.0, start_live
        self.first_kick_off = kick_off or self.teams[0]
        self.last_touch, self.decision, self.log = None, None, []
        self.since = 0.0                # s since the last decision
        self._placed = None
        if start_live:
            self.phase = LIVE
        else:
            self.phase = DEAD
            self._decide(KICK_OFF, self.first_kick_off, (0.0, 0.0), KICK_OFF)

    # --- who is who --------------------------------------------------------
    @staticmethod
    def _owners(world):
        """geom id -> player prefix ("striker" for the mechanical boot)."""
        m, out = world.model, {}
        for g in range(m.ngeom):
            root = m.body(m.body_rootid[m.geom_bodyid[g]]).name
            if root == "striker":
                out[g] = "striker"
            elif root.endswith("pelvis") and root[:-6] in world.teams:
                out[g] = root[:-6]
        return out

    def team_of(self, who):
        return self.world.striker_team if who == "striker" else self.world.teams.get(who)

    def defends(self, team):
        """-1 if `team` defends the west goal in this period, +1 for the east goal."""
        first = -1 if team == self.teams[0] else 1
        return first if self.period == 1 else -first

    def defender_of(self, end):
        return next(t for t in self.teams if self.defends(t) == end)

    def other(self, team):
        return self.teams[1] if team == self.teams[0] else self.teams[0]

    @property
    def ball_in_play(self):
        return self.phase == LIVE

    # --- per step ----------------------------------------------------------
    def update(self):
        if self.phase == ENDED:
            return
        self.since += self.dt
        if self.running:
            self.clock += self.dt
            if self.clock >= self.half_seconds * self.period:
                return self._end_period()
        if self.phase == DEAD:
            return
        touched = self._read_touch()
        pos = self.world.ball_pos
        if self.phase == READY:
            # Law: the ball is in play when it is kicked and clearly moves.
            if touched and np.linalg.norm(pos - self._placed) > MOVED:
                self.phase = LIVE
            return
        self._offences()
        self._boundaries(pos)

    def _read_touch(self):
        """Record the latest real contact between the ball and a player or boot."""
        d = self.world.data
        if not d.ncon:
            return False
        c = d.contact
        g = c.geom
        hit = ((g == self.ball_geom).any(1)) & (c.dist <= 0)
        best, depth = None, 0.0
        for i in np.flatnonzero(hit):
            a, b = g[i]
            who = self.owner.get(int(b if a == self.ball_geom else a))
            if who is not None and (best is None or c.dist[i] < depth):
                best, depth = who, c.dist[i]
        if best is None:
            return False
        self.last_touch = Touch(self.team_of(best), best, float(d.time))
        return True

    def _offences(self):
        """Reserved: fouls, handball, cards and offside. Needs moving players."""
        return None

    def _boundaries(self, pos):
        L, W, R = LENGTH / 2, WIDTH / 2, B.RADIUS
        x, y, z = (float(v) for v in pos)
        last = self.last_touch.team if self.last_touch else None
        if abs(x) - R > L:                              # whole ball over a goal line
            end = 1 if x > 0 else -1
            defender = self.defender_of(end)
            # Post and bar axes split "inside the goal" from "past the frame".
            if abs(y) < GOAL_W / 2 + POST_R and z < GOAL_H + POST_R:
                scorer = self.other(defender)
                self.score[scorer] += 1
                return self._decide(GOAL, scorer, (0.0, 0.0), KICK_OFF, restart_team=defender)
            q = 1 if y >= 0 else -1
            if last == defender:
                return self._decide(CORNER, self.other(defender), (end * (L - 0.3), q * (W - 0.3)), CORNER)
            # Unknown last touch also gives a goal kick: nobody to award a corner to.
            return self._decide(GOAL_KICK, defender,
                                (end * (L - 5.5 + LINE_W / 2), q * (9.16 - LINE_W / 2)), GOAL_KICK)
        if abs(y) - R > W:                              # whole ball over a touchline
            q = 1 if y > 0 else -1
            # Unknown last touch: the throw goes to the team defending that half.
            team = self.other(last) if last else self.defender_of(1 if x >= 0 else -1)
            spot = (min(L - LINE_W, max(-L + LINE_W, x)), q * (W - LINE_W / 2))
            return self._decide(THROW_IN, team, spot, THROW_IN)

    # --- decisions ---------------------------------------------------------
    def _decide(self, kind, team, spot, restart, restart_team=None):
        self.phase = ENDED if kind == FULL_TIME else DEAD
        self.restart_team = restart_team or team
        self.decision = Decision(kind, self.clock, self.period, team, spot, restart, self.last_touch,
                                 tuple(float(v) for v in self.world.ball_pos))
        self.log.append(self.decision)
        self.since = 0.0

    def _end_period(self):
        self.running = False
        if self.period == 1:
            self.clock = self.half_seconds
            self.period = 2
            # The team that did not take the first kick-off starts the second half.
            self._decide(HALF_TIME, self.other(self.first_kick_off), (0.0, 0.0), KICK_OFF)
        else:
            self.clock = 2 * self.half_seconds
            self._decide(FULL_TIME, None, None, None)

    def ball_placed(self, pos):
        """Told by `restart.place_dead_ball` that the ball is back on its spot."""
        if self.phase != DEAD:
            raise RuntimeError("the ball can only be placed while play is stopped")
        self._placed = np.array(pos, dtype=float)
        self.phase = READY
        self.last_touch = None
        self.running = True             # a period starts with its kick-off

    # --- display -----------------------------------------------------------
    def scoreboard(self):
        a, b = self.teams
        mm, ss = divmod(int(self.clock), 60)
        state = {LIVE: "en juego", DEAD: "detenido", READY: "listo para reanudar", ENDED: "terminado"}[self.phase]
        return (f"{a} {self.score[a]} - {self.score[b]} {b}   {mm:02d}:{ss:02d}  {self.period}T",
                f"{self.decision}" if self.decision else "-", state)
