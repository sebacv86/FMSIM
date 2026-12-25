"""Ready-made experiments shared by the interactive lab, the video and the tests.

Each one sets initial conditions only. After that, physics decides.
"""
import math
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from . import ball as B
from .athlete import Athlete
from .balance import StandingBalance
from .player import Player
from .referee import DEAD, Referee
from .restart import place_dead_ball
from .world import LENGTH, WIDTH, World

RED, BLUE, GREEN = "0.85 0.15 0.15 1", "0.15 0.3 0.85 1", "0.1 0.65 0.35 1"


@dataclass
class Experiment:
    title: str
    world: World
    duration: float                                  # s
    camera: Callable                                 # (world) -> lookat, distance, azimuth, elevation
    events: list = field(default_factory=list)       # (time, function(world))
    ghost: World = None                              # same shot without air
    speed: float = 1.0                               # playback speed
    referee: Referee = None                          # reads the world after every step
    restart_after: float = None                      # s of stopped play before the ball is put back
    players: list = field(default_factory=list)      # Player objects, for the lab overlay
    director: Callable = None                        # (experiment) -> None, every step: gives the orders
    _next: int = 0

    def step(self, n=1):
        for _ in range(n):
            while self._next < len(self.events) and self.world.data.time >= self.events[self._next][0]:
                self.events[self._next][1](self.world)
                self._next += 1
            if self.director:
                self.director(self)
            self.world.step()
            if self.ghost:
                self.ghost.step()
            r = self.referee
            if r:
                r.update()
                if self.restart_after is not None and r.phase == DEAD and r.since >= self.restart_after:
                    place_dead_ball(self.world, r)


def drop():
    w = World(striker=False)
    w.place_ball((0, 0, 2 + B.RADIUS))
    return Experiment("Pique: caida desde 2 m (prueba FIFA)", w, 4.0,
                      lambda w: ((0, 0, 0.9), 4.5, 90, -8))


def roll():
    w = World(striker=False)
    w.place_ball((-3, 0, B.RADIUS), (3.25, 0, 0), (0, 3.25 / B.RADIUS, 0))
    return Experiment("Rodada: frena sola por el cesped", w, 6.0,
                      lambda w: ((0.3, 0, 0.2), 6.5, 90, -18))


SHOT = dict(speed=23, pitch_deg=4, low=0.02, yaw_deg=-41, face_deg=22)
SPOT = (30, 4, B.RADIUS)


def free_kick():
    dx, dy = 52.5 - SPOT[0], -SPOT[1]
    n = math.hypot(dx, dy)
    ux, uy = dx / n, dy / n
    yaw = math.degrees(math.atan2(-uy, -ux))
    players = [dict(prefix=f"wall{i}_", yaw=yaw, shirt=BLUE,
                    pos=(SPOT[0] + ux * 9.3 - uy * o, SPOT[1] + uy * 9.3 + ux * o))
               for i, o in enumerate((-0.93, -0.31, 0.31, 0.93))]
    players.append(dict(prefix="keeper_", yaw=180, shirt=GREEN, pos=(51.9, 0.6)))
    w, g = World(players), World(air=False)
    w.controllers.append(StandingBalance(w.model, [p["prefix"] for p in players]))
    for x in (w, g):
        x.place_ball(SPOT)
    kick = lambda _: [x.aim_striker(**SHOT) for x in (w, g)]
    return Experiment("Tiro libre: el efecto nace del contacto con el botin", w, 2.6,
                      lambda w: ((38, 1.6, 1.0), 14.5, -4, -9), [(0.6, kick)], ghost=g, speed=0.5)


def crossbar():
    w = World()
    w.place_ball((41.5, 0, 0.11), (24, 0.4, 7.6))
    return Experiment("Travesano: rebote real", w, 2.2,
                      lambda w: ((49.5, 0, 1.5), 10, 50, -8), speed=0.5)


def _push(impulse, body="p_thorax", direction=(1, 0)):
    """Shove spread over 0.1 s, standing in for an opponent's shoulder."""
    def start(w):
        w.data.xfrc_applied[w.model.body(body).id, :2] = np.array(direction) * impulse / 0.1

    def stop(w):
        w.data.xfrc_applied[w.model.body(body).id] = 0
    return start, stop


def balance():
    w = World([dict(prefix="p_", shirt=RED)])
    w.controllers.append(StandingBalance(w.model, "p_"))
    w.place_ball((6, 0.02, B.RADIUS))               # at rest until the boot kicks it
    a, b = _push(20), _push(45)
    # Arrives at hip height at about 13 m/s, like a firm pass struck from 6 m.
    shot = lambda w: w.aim_striker(11.5, pitch_deg=5, low=0.02, yaw_deg=180)
    return Experiment("Equilibrio con sus propias articulaciones", w, 8.0,
                      lambda w: ((0.3, 0, 0.95), 5.2, 115, -8),
                      [(1.0, a[0]), (1.1, a[1]), (3.15, shot), (5.6, b[0]), (5.7, b[1])])


def crowd(n=22, speed=4.0):
    """Two lines of players thrown at each other: the worst case for contacts."""
    half, players = n // 2, []
    for i in range(n):
        side = 1 if i < half else -1
        players.append(dict(prefix=f"p{i}_", pos=(-side * 0.55, (i % half - (half - 1) / 2) * 0.6),
                            yaw=0 if side > 0 else 180, shirt=RED if side > 0 else BLUE))
    w = World(players, striker=False)
    w.controllers.append(StandingBalance(w.model, [p["prefix"] for p in players]))
    w.place_ball((0, 0, 0.6))

    def charge(w):
        for i in range(n):
            v = w.model.joint(f"p{i}_root").dofadr[0]
            w.data.qvel[v:v + 2] = [speed if i < half else -speed, 0.4 * (-1) ** i]
    return Experiment("22 cuerpos chocando", w, 4.0,
                      lambda w: ((0, 0, 0.6), 8.5, 65, -20), [(0.5, charge)], speed=0.7)


# --- Laws of the game: one case each. The boot kicks, the referee only watches.
def _ruled(title, spot, team, shot, camera, duration=4.0, restart_after=1.5, speed=1.0):
    """Ball at rest on `spot`; the mechanical boot of `team` kicks it at 0.3 s."""
    w = World()
    w.striker_team = team
    w.place_ball((*spot, B.RADIUS))
    return Experiment(title, w, duration, camera, [(0.3, lambda w: w.aim_striker(**shot))],
                      speed=speed, referee=Referee(w, start_live=True), restart_after=restart_after)


def rule_goal():
    return _ruled("Reglamento: gol (la pelota entera cruza la linea)", (40, 1.5), "A",
                  dict(speed=16, pitch_deg=6, low=0.02, yaw_deg=-4),
                  lambda w: ((48, 0, 1.0), 13, 60, -14), duration=5.0)


def rule_throw_in():
    return _ruled("Reglamento: lateral (sale por el aire)", (10, 28), "A",
                  dict(speed=13, pitch_deg=20, low=0.05, yaw_deg=70),
                  lambda w: ((11, 33, 1.0), 12, 20, -14))


def rule_corner():
    return _ruled("Reglamento: corner (la saca el que defiende)", (47, 12), "B",
                  dict(speed=12, pitch_deg=8, low=0.03, yaw_deg=25),
                  lambda w: ((50, 15, 1.0), 13, 120, -16), duration=5.0)


def rule_goal_kick():
    return _ruled("Reglamento: saque de arco (pasa por arriba del travesano)", (36, 0), "A",
                  dict(speed=20, pitch_deg=8, low=0.02, yaw_deg=0),
                  lambda w: ((48, 0, 1.6), 15, 60, -10), duration=5.0)


def rule_on_the_line():
    """Rolls along the touchline, most of it outside but still over the line: no call."""
    w = World(striker=False)
    y = WIDTH / 2 + 0.06
    w.place_ball((-4, y, B.RADIUS), (3.25, 0, 0), (0, 3.25 / B.RADIUS, 0))
    return Experiment("Reglamento: pisa la linea sin salir del todo (sigue en juego)", w, 6.0,
                      lambda w: ((0, WIDTH / 2, 0.1), 5.5, 90, -35),
                      referee=Referee(w, start_live=True), restart_after=1.5)


# --- Moving players (simplified body, see athlete.py). Orders only. ------------
def _team(*specs):
    w = World([dict(driven=True, **s) for s in specs], striker=False)
    return w, [Athlete(w, s["prefix"]) for s in specs]


def run_laps():
    """One player sprints between two marks, turning round at each."""
    w, (p,) = _team(dict(prefix="p_", team="A", pos=(-15, 0), shirt=RED))
    w.place_ball((0, 6, B.RADIUS))
    marks, state = [(15.0, 0.0), (-15.0, 0.0)], {"i": 0}

    def director(e):
        if not p.busy:
            p.go_to(marks[state["i"] % 2])
            state["i"] += 1
    return Experiment("Movimiento: correr, frenar y dar la vuelta", w, 20.0,
                      lambda w: ((float(p.pos[0]) * 0.6, 0, 0.9), 16, 90, -12), players=[p], director=director)


def shoot():
    """A player runs to the ball and shoots at the east goal."""
    w, (p,) = _team(dict(prefix="p_", team="A", pos=(34, 4), shirt=RED))
    w.place_ball((42, 1.5, B.RADIUS))
    state = {"sent": False}

    def director(e):
        if not state["sent"] and w.data.time > 0.3:
            p.kick_to((LENGTH / 2 + 1, -1.0), speed=12)
            state["sent"] = True
    return Experiment("Movimiento: correr a la pelota y patear al arco", w, 8.0,
                      lambda w: ((45, 1, 1.0), 14, 40, -14), players=[p], director=director,
                      referee=Referee(w, start_live=True))


def passing():
    """Two players pass the ball to each other along the ground."""
    w, (a, b) = _team(dict(prefix="a_", team="A", pos=(-7, 0), shirt=RED),
                      dict(prefix="b_", team="B", pos=(7, 1), yaw=180, shirt=BLUE))
    w.place_ball((-5.5, 0.5, B.RADIUS))
    state = {"turn": a, "kicks": 0}
    home = {a: np.array([-7.0, 0.0]), b: np.array([7.0, 1.0])}

    def director(e):
        p = state["turn"]
        q = b if p is a else a
        if p.task != "kick" and p.kick is None and p.kicks == state["kicks"]:
            p.kick_to(home[q])
        elif p.kicks > state["kicks"]:
            if float(np.hypot(*w.ball_vel[:2])) < 2.0:    # missed or scuffed it: same player again
                state["kicks"] = p.kicks
                return
            state["turn"], state["kicks"] = q, q.kicks    # ball is on its way: the other one plays
            p.go_to(home[p], speed=3.0, facing=math.atan2(*(home[q] - home[p])[::-1]))
    return Experiment("Movimiento: pases entre dos jugadores", w, 30.0,
                      lambda w: ((0, 0, 0.9), 16, 90, -18), players=[a, b], director=director,
                      referee=Referee(w, start_live=True))


# --- Earlier players: free bodies that balance on their own joints. Kept for reference.
def old_run_laps():
    """One player runs between two marks, turning round at each."""
    w = World([dict(prefix="p_", team="A", pos=(-12, 0), shirt=RED)], striker=False)
    w.place_ball((0, 6, B.RADIUS))
    p = Player(w, "p_")
    marks, state = [(12.0, 0.0), (-12.0, 0.0)], {"i": 0}

    def director(e):
        if not p.busy and not p.fallen:
            p.go_to(marks[state["i"] % 2])
            state["i"] += 1
    return Experiment("Version anterior (sin ayudas): correr, frenar y dar la vuelta", w, 40.0,
                      lambda w: ((0, 0, 0.9), 22, 90, -14), players=[p], director=director)


def old_shoot():
    """A player walks to the ball and kicks it at the east goal."""
    w = World([dict(prefix="p_", team="A", pos=(40, 1.2), shirt=RED)], striker=False)
    w.place_ball((45, 0.5, B.RADIUS))
    p = Player(w, "p_")
    state = {"sent": False}

    def director(e):
        if not state["sent"] and w.data.time > 0.3:
            p.kick_to((LENGTH / 2 + 1, 0))
            state["sent"] = True
    return Experiment("Version anterior (sin ayudas): ir a la pelota y patear al arco", w, 22.0,
                      lambda w: ((46, 1, 1.0), 13, 35, -14), players=[p], director=director,
                      referee=Referee(w, start_live=True))


def old_passing():
    """Two players pass the ball to each other. Whoever is nearer to a slow ball plays it."""
    w = World([dict(prefix="a_", team="A", pos=(-8, 0), shirt=RED),
               dict(prefix="b_", team="B", pos=(8, 0), yaw=180, shirt=BLUE)], striker=False)
    w.place_ball((-6.6, 0.3, B.RADIUS))
    a, b = Player(w, "a_"), Player(w, "b_")
    home = {a: np.array([-8.0, 0.0]), b: np.array([8.0, 0.0])}

    def director(e):
        ball = w.ball_pos[:2]
        if float(np.hypot(*w.ball_vel[:2])) > 1.0 or a.task == "kick" or b.task == "kick":
            return
        near, far = (a, b) if np.hypot(*(ball - a.pos)) <= np.hypot(*(ball - b.pos)) else (b, a)
        if not near.fallen:
            near.kick_to(far.pos if not far.fallen else home[far])
    return Experiment("Version anterior (sin ayudas): pases entre dos jugadores", w, 90.0,
                      lambda w: ((0, 0, 0.9), 22, 90, -20), players=[a, b], director=director,
                      referee=Referee(w, start_live=True))


ALL = {"1": drop, "2": roll, "3": free_kick, "4": crossbar, "5": balance, "6": crowd,
       "7": rule_goal, "8": rule_throw_in, "9": rule_corner, "10": rule_goal_kick, "11": rule_on_the_line,
       "12": run_laps, "13": shoot, "14": passing,
       "15": old_run_laps, "16": old_shoot, "17": old_passing}
