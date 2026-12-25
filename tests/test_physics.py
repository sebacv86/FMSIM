"""Physics acceptance tests. Ranges come from the sources in PHYSICS.md."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fmclaude import ball as B, experiments as X          # noqa: E402
from fmclaude.world import World                          # noqa: E402


def rebound(w, x, y, surface):
    w.place_ball((x, y, surface + 2 + B.RADIUS))
    top, hit = 0.0, False
    for _ in range(2500):
        w.step()
        h, vz = w.ball_pos[2] - B.RADIUS - surface, w.ball_vel[2]
        hit |= h < 0
        if hit and vz > 0:
            top = max(top, h)
        if hit and h > 0 and vz < 0:
            return top
    return top


def test_rebound_on_turf():
    assert 0.60 <= rebound(World(striker=False), 3, 3, 0) <= 0.85


def test_rebound_on_rigid_steel():
    # Same contact settings as the goal frame, on a flat plate.
    import fmclaude.world as W
    old = W.E_TURF, B.GRASS_DRAG
    W.E_TURF, B.GRASS_DRAG = W.E_POST, 0.0
    try:
        assert 1.35 <= rebound(World(striker=False), 3, 3, 0) <= 1.55
    finally:
        W.E_TURF, B.GRASS_DRAG = old


def test_roll_distance():
    # 3.25 m/s: speed of a hollow ball leaving a 1 m ramp on two rails.
    w = World(striker=False)
    w.place_ball((0, 0, B.RADIUS), (3.25, 0, 0), (0, 3.25 / B.RADIUS, 0))
    w.step(10000)
    assert 4.0 <= w.ball_pos[0] <= 8.0
    assert np.linalg.norm(w.ball_vel) < 0.05


def test_angled_rebound():
    w = World(striker=False)
    a, v = math.radians(15), 50 / 3.6
    w.place_ball((0, 0, 0.3), (v * math.cos(a), 0, -v * math.sin(a)))
    before, touched = v, False
    for _ in range(1000):
        if not touched:
            before = np.linalg.norm(w.ball_vel)
        w.step()
        touched |= w.data.ncon > 0
        if touched and w.ball_pos[2] > B.RADIUS + 0.03:
            break
    assert 0.45 <= np.linalg.norm(w.ball_vel) / before <= 0.60


def test_kick_contact_time():
    w = World()
    w.place_ball((0, 0, B.RADIUS))
    w.aim_striker(20, 12, 0.02)
    pair, ms = {w.model.geom("ball").id, w.model.geom("striker").id}, 0
    for _ in range(80):
        w.step()
        ms += any(set(c.geom.tolist()) == pair for c in w.data.contact)
    assert 7 <= ms <= 12


def test_curl_direction_and_drag():
    def fly(spin):
        w = World(striker=False)
        w.place_ball((0, 0, 1), (25, 0, 8), (0, 0, spin))
        w.step(800)
        return w.ball_pos
    left, none, right = fly(50), fly(0), fly(-50)
    assert left[1] > 0.5 and abs(none[1]) < 1e-3 and right[1] < -0.5
    assert none[0] < 25 * 0.8                      # drag slows it down


def test_drag_crisis_where_full_size_balls_have_it():
    # Asai et al. 2007 as plotted by Goff & Carre 2012: high drag up to about
    # 10 m/s, low from about 15 m/s. Goff & Carre measured 0.17 at 15.6-19.3 m/s.
    assert B.drag_coefficient(9) > 0.45
    assert 0.25 < B.drag_coefficient(12.4) < 0.45
    assert 0.15 <= B.drag_coefficient(16) <= 0.22


def test_no_energy_from_nothing():
    w = World(striker=False)
    w.place_ball((0, 0, 3), (6, 2, 0), (10, -20, 15))

    def energy():
        v, s = w.ball_vel, w.ball_spin
        return 0.5 * B.MASS * v @ v + 0.5 * B.INERTIA * s @ s + B.MASS * 9.81 * w.ball_pos[2]
    last = start = energy()
    for _ in range(8000):
        w.step()
        if w.ball_pos[2] > B.RADIUS + 0.01:         # elastic energy is hidden while squashed
            now = energy()
            assert now <= last + 0.02 * start
            last = min(last, now)


def test_fast_ball_never_crosses_the_frame():
    w = World(striker=False)
    for dy in np.linspace(-0.1, 0.1, 5):
        w.place_ball((50, 3.72 + dy, 1.0), (45, 0, 0))
        w.step(60)
        inside_post = abs(w.ball_pos[1] - 3.72) < 0.1 and w.ball_pos[0] > 52.6
        assert not inside_post


def test_goal_is_held_by_the_net():
    w = World(striker=False)
    w.place_ball((45, 1, 1.0), (35, 0, 2))
    w.step(3000)
    assert 52.5 < w.ball_pos[0] < 54.7


def overlap(e, seconds):
    """Deepest body-to-body overlap between different players, in metres."""
    m, worst = e.world.model, 0.0
    for _ in range(int(seconds / m.opt.timestep)):
        e.step()
        c = e.world.data.contact
        if len(c.dist):
            b = m.geom_bodyid[c.geom]
            other = (m.body_rootid[b[:, 0]] != m.body_rootid[b[:, 1]]) & (b > 0).all(1) \
                & (b != e.world.ball_id).all(1)
            if other.any():
                worst = min(worst, c.dist[other].min())
    return -worst


def test_22_bodies_do_not_overlap():
    assert overlap(X.crowd(), 3.0) < 0.005


def test_balance_holds_then_falls():
    e = X.balance()
    e.step(3000)
    assert e.world.data.body("p_head").xpos[2] > 1.4     # survives a 20 N s shove
    e.step(5000)
    assert e.world.data.body("p_head").xpos[2] < 1.0     # 45 N s knocks it down


def test_curled_free_kick_scores_only_with_air():
    e = X.free_kick()
    crossed = {}
    for _ in range(2600):
        e.step()
        for name, w in (("air", e.world), ("vacuum", e.ghost)):
            if name not in crossed and w.ball_pos[0] > 52.6:
                crossed[name] = w.ball_pos
    y, z = crossed["air"][1:]
    assert abs(y) < 3.55 and z < 2.33
    assert abs(crossed["vacuum"][1]) > 3.72


def test_same_start_gives_same_result():
    def run():
        e = X.crowd(6)
        e.step(1500)
        return e.world.data.qpos.copy()
    assert np.array_equal(run(), run())


def test_crossbar_shot_hits_the_bar_and_comes_back():
    e = X.crossbar()
    bar, hit = e.world.model.geom("e_bar").id, False
    for _ in range(1500):
        e.step()
        hit |= any(bar in c.geom for c in e.world.data.contact)
    assert hit and e.world.ball_vel[0] < -5
