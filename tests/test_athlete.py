"""Simplified players: body driven within human limits, real leg-to-ball contact."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fmclaude import ball as B                     # noqa: E402
from fmclaude.athlete import LIMITS, Athlete       # noqa: E402
from fmclaude.world import World                   # noqa: E402


def one_player(ball):
    w = World([dict(prefix="p_", driven=True)], striker=False)
    w.place_ball((*ball, B.RADIUS))
    return w, Athlete(w, "p_")


def test_sprints_brakes_and_stops_on_the_mark():
    w, p = one_player((0, 20))
    p.go_to((20.0, 0.0))
    toes = [w.model.body(n).id for n in ("p_l_toes", "p_r_toes")]
    top, low, push = 0.0, 1.0, 0.0
    while p.busy and w.data.time < 8:
        w.step(50)
        push = max(push, float(np.hypot(*w.data.ctrl[p.ra[:2]])) / 75.0)
        top = max(top, float(p.vel[0]))
        low = min(low, *(w.data.xpos[t][2] for t in toes))
    assert not p.busy and w.data.time < 5.5, "20 m should take under 5.5 s"
    assert np.hypot(*(p.pos - [20, 0])) < 0.1
    assert 6.5 < top < LIMITS["top_speed"] + 0.8
    limit = math.hypot(max(LIMITS["accel"], LIMITS["brake"]), LIMITS["side"])
    assert push <= limit + 1e-6, "the ground push may not exceed what a person manages"
    assert low > 0.025 - 0.005, "boots may not sink more than 5 mm into the turf"
    assert np.allclose(w.ball_pos[:2], (0, 20), atol=1e-3)


def test_pass_goes_where_it_is_aimed_and_about_as_far():
    w, p = one_player((2.0, 0.5))
    target = np.array([12.0, 3.0])
    p.kick_to(target, pace=1.0)
    aim, start, moved, best = math.atan2(2.5, 10.0), None, False, 0.0
    while w.data.time < 14:
        w.step(20)
        if p.kick is not None and start is None:
            start = w.ball_pos.copy()
        v = w.ball_vel
        if np.hypot(*v[:2]) > best:
            best, way = float(np.hypot(*v[:2])), math.atan2(v[1], v[0])
        if p.kicks and np.hypot(*v[:2]) < 0.05:
            break
    assert p.kicks == 1 and start is not None
    assert np.allclose(start[:2], (2.0, 0.5), atol=0.01), "the ball was moved before the swing"
    assert abs(math.degrees(way - aim)) < 3.0
    assert np.hypot(*(w.ball_pos[:2] - target)) < 3.0
