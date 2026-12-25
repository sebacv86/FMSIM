"""Can this PC simulate 22 bodies in real time? Usage: python benchmark.py"""
import time

from fmclaude import experiments as X
from fmclaude.balance import StandingBalance
from fmclaude.world import World

THREADS = (0, 4)        # 0 = single thread


def spread(threads):
    """22 players standing in match-like positions, several metres apart."""
    players = [dict(prefix=f"p{i}_", pos=(-36 + 12 * (i % 7), -18 + 11 * (i // 7))) for i in range(22)]
    w = World(players, striker=False, threads=threads)
    w.controllers.append(StandingBalance(w.model, [p["prefix"] for p in players]))
    w.step(300)
    return w


def clash(threads):
    """22 players thrown at each other: the worst case for contacts."""
    e = X.crowd()
    e.world.use_threads(threads)
    e.step(600)
    return e.world


def measure(make, seconds, control):
    """Speed as a multiple of real time. Without `control`, physics only."""
    out = []
    for threads in THREADS:
        world = make(threads)
        if not control:
            world.controllers = []
        n = int(seconds / world.model.opt.timestep)
        t = time.perf_counter()
        world.step(n)
        out.append(seconds / (time.perf_counter() - t))
    return out


if __name__ == "__main__":
    print("1.00 = justo en tiempo real. 1000 pasos por segundo.\n")
    print(f"{'':<44}{'1 hilo':>8}{'4 hilos':>9}")
    for label, make, seconds, control in (
            ("22 repartidos, solo fisica", spread, 3, False),
            ("22 repartidos, fisica + control", spread, 3, True),
            ("22 chocando (peor caso), solo fisica", clash, 2, False),
            ("22 chocando (peor caso), fisica + control", clash, 2, True)):
        a, b = measure(make, seconds, control)
        print(f"{label:<44}{a:>8.2f}{b:>9.2f}   {'OK' if b >= 1 else 'NO alcanza'}", flush=True)
