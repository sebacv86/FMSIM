"""Referee edge cases: Laws 9 and 10 decided on the whole ball, ground or air."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fmclaude import ball as B, experiments as X, referee as R     # noqa: E402
from fmclaude.restart import place_dead_ball                       # noqa: E402
from fmclaude.world import GOAL_H, LENGTH, LINE_W, POST_R, WIDTH, World   # noqa: E402

L, W, EPS = LENGTH / 2, WIDTH / 2, 0.01


def rule(pos, vel=(0, 0, 0), steps=1, **kw):
    """Ball already in play at `pos`; return the referee after `steps`."""
    w = World(striker=False)
    w.place_ball(pos, vel)
    r = R.Referee(w, start_live=True, **kw)
    for _ in range(steps):
        w.step()
        r.update()
        if r.decision:
            break
    return r


def test_geometry_lines_are_inside_the_pitch():
    m = World(striker=False).model
    post = m.geom("e_post_l")
    # Post axis on the centre of the goal line; its outer face on the 105 m limit.
    assert abs(m.geom_pos[post.id][0] + POST_R - L) < 1e-6
    assert POST_R * 2 == LINE_W
    paint = [g for g in range(m.ngeom) if m.geom_contype[g] == 0 and m.geom_rgba[g][:3].min() == 1]
    reach = max(abs(m.geom_pos[g][1]) + m.geom_size[g][1] for g in paint if m.geom_size[g][0] > 40)
    assert abs(reach - W) < 1e-6                    # touchline outer edge = 34 m


def test_ball_on_the_line_is_still_in_play():
    assert rule((0, W + B.RADIUS - EPS, B.RADIUS)).decision is None          # touchline
    assert rule((L + B.RADIUS - EPS, 0, B.RADIUS)).decision is None          # goal line, in the goal mouth
    assert rule((L + B.RADIUS - EPS, 20, B.RADIUS)).decision is None         # goal line, wide


def test_whole_ball_over_the_line_is_out_or_goal():
    r = rule((10, W + B.RADIUS + EPS, B.RADIUS))
    assert r.decision.kind == R.THROW_IN and not r.ball_in_play
    r = rule((L + B.RADIUS + EPS, 0, B.RADIUS))
    assert r.decision.kind == R.GOAL and r.score == {"A": 1, "B": 0}
    assert r.decision.restart == R.KICK_OFF and r.restart_team == "B"
    r = rule((-L - B.RADIUS - EPS, 0, B.RADIUS))
    assert r.score == {"A": 0, "B": 1}


def test_ball_leaves_through_the_air():
    r = rule((0, W - 1, 3.0), (0, 15, 2), steps=400)
    d = r.decision
    assert d.kind == R.THROW_IN and d.ball[2] > 2.5                 # called in flight, not on landing
    assert W + B.RADIUS < d.ball[1] < W + B.RADIUS + 0.03


def test_goal_under_the_bar_but_not_over_it():
    under = rule((L - 3, 0, GOAL_H - 0.4), (25, 0, 1), steps=400)
    assert under.decision.kind == R.GOAL
    over = rule((L - 3, 0, GOAL_H + 0.5), (25, 0, 1), steps=400)
    assert over.decision.kind == R.GOAL_KICK and over.score == {"A": 0, "B": 0}
    wide = rule((L - 3, 4.3, 1.0), (25, 0, 1), steps=400)
    assert wide.decision.kind == R.GOAL_KICK


@pytest.mark.parametrize("key, kind, team, toucher", [
    ("7", R.GOAL, "A", "A"), ("8", R.THROW_IN, "B", "A"), ("9", R.CORNER, "A", "B"),
    ("10", R.GOAL_KICK, "B", "A"), ("11", None, None, None)])
def test_lab_cases_and_last_touch(key, kind, team, toucher):
    e = X.ALL[key]()
    e.restart_after = None
    for _ in range(2500):
        e.step()
        if e.referee.decision:
            break
    d = e.referee.decision
    if kind is None:
        assert d is None and e.referee.ball_in_play
    else:
        assert (d.kind, d.team) == (kind, team)
        assert (d.last_touch.who, d.last_touch.team) == ("striker", toucher)    # from a real contact


def test_restart_only_while_play_is_stopped():
    w = World()
    w.striker_team = "B"
    r = R.Referee(w, start_live=True)
    with pytest.raises(RuntimeError):
        place_dead_ball(w, r)                       # ball in play: never
    w.place_ball((10, W + 1, B.RADIUS))
    w.step(), r.update()
    spot = place_dead_ball(w, r)
    assert r.phase == R.READY and abs(spot[1]) < W and spot[0] == 10
    with pytest.raises(RuntimeError):
        place_dead_ball(w, r)                       # already placed
    for _ in range(50):                             # nobody kicks: still not in play
        w.step(), r.update()
    assert r.phase == R.READY
    w.aim_striker(10, yaw_deg=-90)
    for _ in range(200):
        w.step(), r.update()
    assert r.ball_in_play and r.last_touch.team == "B"


def test_clock_halves_and_ends():
    w = World(striker=False)
    r = R.Referee(w, half_seconds=0.05)
    assert r.decision.kind == R.KICK_OFF and r.decision.team == "A" and r.defends("A") == -1
    w.step(), r.update()
    assert r.clock == 0                             # the clock waits for the kick-off
    place_dead_ball(w, r)
    for _ in range(60):
        w.step(), r.update()
    assert r.decision.kind == R.HALF_TIME and r.period == 2 and r.restart_team == "B"
    assert r.defends("A") == 1 and abs(r.clock - 0.05) < 1e-9
    place_dead_ball(w, r)
    for _ in range(60):
        w.step(), r.update()
    assert r.decision.kind == R.FULL_TIME and r.phase == R.ENDED
    with pytest.raises(RuntimeError):
        place_dead_ball(w, r)
