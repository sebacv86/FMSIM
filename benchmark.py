"""Can this PC simulate 22 bodies in real time? Usage: python benchmark.py"""
import time

import mujoco

from fmsim import experiments as X
from fmsim.balance import StandingBalance
from fmsim.world import World


def measure(label, world, seconds, controllers):
    """Time only the C physics unless `controllers` is set (they run in Python)."""
    n = int(seconds / world.model.opt.timestep)
    t = time.perf_counter()
    if controllers:
        world.step(n)
    else:
        for _ in range(n):
            mujoco.mj_step(world.model, world.data)
    x = seconds / (time.perf_counter() - t)
    print(f"{label:<48} {x:5.2f} x tiempo real   {'OK' if x >= 1 else 'NO alcanza'}", flush=True)


def spread():
    """22 players standing in match-like positions, several metres apart."""
    players = [dict(prefix=f"p{i}_", pos=(-36 + 12 * (i % 7), -18 + 11 * (i // 7))) for i in range(22)]
    w = World(players, striker=False)
    w.controllers.append(StandingBalance(w.model, [p["prefix"] for p in players]))
    w.step(300)
    return w


def clash():
    e = X.crowd()
    e.step(600)
    return e.world


if __name__ == "__main__":
    print("1.00 = justo en tiempo real. Un solo nucleo, 1000 pasos por segundo.\n")
    measure("22 repartidos, solo fisica", spread(), 3, False)
    measure("22 repartidos, fisica + control en Python", spread(), 3, True)
    measure("22 chocando a la vez (peor caso), solo fisica", clash(), 2, False)
