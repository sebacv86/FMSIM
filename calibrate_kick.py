"""Measure what the simplified player's kick does and store it in fmclaude/athlete.json.

For each foot speed: ball speed off the boot and how far the ball travels before
it stops. `Athlete.kick_to` reads these tables to choose the swing. Run it again
after changing the kick or the ball physics. Takes about a minute.
"""
import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from fmclaude import athlete as A
from fmclaude import ball as B
from fmclaude.world import World

FILE = Path(A.__file__).with_name("athlete.json")


def measure(foot):
    w = World([dict(prefix="p_", driven=True)], striker=False)
    w.place_ball((1.5, 0.3, B.RADIUS))
    p = A.Athlete(w, "p_")
    A.foot_speed = lambda v: foot
    A.KICK["foot_max"] = 99.0                    # measure past the limit stored last time
    p.kick_to((60, 0.3), 10)
    top, seen = 0.0, False
    while w.data.time < 40:
        w.step()
        v = float(np.linalg.norm(w.ball_vel))
        top = max(top, v)
        seen = seen or p.kicks > 0
        if seen and v < 0.05:
            break
    return foot, round(top, 2), round(float(w.ball_pos[0] - 1.5), 2)


if __name__ == "__main__":
    feet = [1, 1.5, 2, 2.5, 3, 3.5, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 18, 20]
    with Pool(9) as pool:
        rows = pool.map(measure, feet)
    table, roll = [], []
    for foot, ball, dist in rows:
        print(f"foot {foot:5.1f} m/s   ball {ball:5.2f} m/s   travels {dist:6.2f} m")
        if not table or (ball > table[-1][1] + 0.2 and dist > roll[-1][1] + 0.2):
            table.append([foot, ball])
            roll.append([ball, dist])
    data = json.loads(FILE.read_text())
    data["kick"]["table"], data["kick"]["roll"] = table, roll
    data["kick"]["foot_max"] = table[-1][0]
    FILE.write_text(json.dumps(data, indent=1))
