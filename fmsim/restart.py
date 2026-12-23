"""TEMPORARY EXCEPTION to golden rule 2 ("the ball only receives forces").

Players cannot walk yet, so nobody can fetch the ball and carry it to the
spot. Until they can, the ball is put back by code, here and ONLY here, and
only while play is stopped. Remove this module when players can do it
themselves (tracked in PLAN.md).
"""
from . import ball as B
from .referee import DEAD


def place_dead_ball(world, referee):
    """Put the dead ball at rest on the spot of the referee's last decision."""
    if referee.phase != DEAD or referee.ball_in_play:
        raise RuntimeError("place_dead_ball: the ball is in play or already placed")
    x, y = referee.decision.spot
    pos = (x, y, B.RADIUS)
    world.place_ball(pos)
    referee.ball_placed(pos)
    return pos
