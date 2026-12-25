"""Moving players: walk to a point, kick a ball. Joint torques only."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fmclaude import ball as B                     # noqa: E402
from fmclaude.player import Player                 # noqa: E402
from fmclaude.world import World                   # noqa: E402


def one_player(ball):
    w = World([dict(prefix="p_")], striker=False)
    w.place_ball((*ball, B.RADIUS))
    return w, Player(w, "p_")


def test_walks_to_a_point_and_stops_on_its_own_legs():
    w, p = one_player((0, 20))
    p.max_speed = 1.3
    p.go_to((3.0, 1.0))
    ball = w.model.body("ball").id
    dofs = w.model.joint("p_root").dofadr[0]
    while p.busy and w.data.time < 12:
        w.step(100)
        # Golden rule 3: nothing but the joints may push the player.
        assert not np.delete(w.data.xfrc_applied, ball, axis=0).any()
        assert not w.data.qfrc_applied[dofs:dofs + 6].any()
    assert not p.busy, "did not arrive in 12 s"
    w.step(1500)
    assert not p.fallen
    assert np.hypot(*(p.pos - (3.0, 1.0))) < 0.9        # it still overshoots: see BUGS.md B10


def test_kicks_the_ball_at_the_target_and_stays_up():
    w, p = one_player((1.3, -0.08))
    target = np.array([14.0, 0.0])
    p.kick_to(target)
    while w.data.time < 12 and not p.gait.kicks:
        w.step(10)
        assert p.gait.kicking or p.gait.kicks or np.hypot(*w.ball_vel[:2]) < 1.0, "ball moved before the swing"
    assert p.gait.kicks == 1, "no kick in 12 s"
    v = w.ball_vel[:2]
    assert v[0] > 3.0, f"weak kick: {v[0]:.1f} m/s"
    assert abs(np.degrees(np.arctan2(v[1], v[0]))) < 20
    w.step(2000)
    assert not p.fallen
