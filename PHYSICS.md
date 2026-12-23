# Physics: sources, results, gaps

## Checked against published ranges

| Test | Simulation | Reference |
|---|---|---|
| Drop from 2 m on turf | 0.70 m | 0.60-0.85 m, FIFA Quality Pro turf [1] |
| Drop from 2 m on rigid plate | 1.35 m | 1.35-1.55 m, FIFA Quality Pro ball [2] |
| Ball roll from the ramp | 6.7 m | 4-8 m, FIFA Quality Pro turf [1] |
| Angled rebound, speed kept | 45-60 % (test asserts it) | 45-60 %, dry [1] |
| Boot-ball contact time | 7-12 ms (test asserts it) | 9.0 +/- 0.4 ms measured [3] |

Turf friction, rolling resistance, grass drag and rebound damping were tuned to
land in these ranges. They are fits, not independent predictions. The ramp exit
speed (3.25 m/s) and the angled test (50 km/h, 15 degrees) are our reading of
the FIFA procedure; check them against the test manual.

Contact time was not tuned: stiffness comes from ball pressure (0.8 bar).

## Aerodynamics

- Drag: 0.5 below about 6 m/s, 0.2 above about 9 m/s [4].
- Magnus: 0.32 at spin parameter 0.43 [4], 0.35 at 0.5 [5].
- Source [5] places the drag crisis near 14 m/s for its balls, not 6-9 m/s.
  We follow [4]. This matters for slow passes and should be revisited.

## Benchmark (22 bodies, single core, 1000 steps per second)

1.00 = exactly real time. Run with `python benchmark.py`.

Machine: Ryzen 7 3700X, 32 GB, RX 5700 XT, Windows 11, Python 3.14.4,
MuJoCo 4.2.0. Date: 2026-12-23, version 0.1.0.

| Case | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| 22 spread out, physics only | 1.21 | 1.30 | 1.34 |
| 22 spread out, physics + Python control | 0.82 | 0.87 | 0.87 |
| 22 colliding at once (worst case), physics only | 1.11 | 1.13 | 1.09 |

Caveat: the PC was not idle. Total CPU load just before the runs was about
21 %, so these are a lower bound. Repeat with everything closed.

Physics alone runs in real time with little margin. With the standing
controller in Python it does not (0.82 to 0.87).

Same machine and date, version 0.2.2 (one balance controller for all players,
same results bit for bit). CPU load before the runs about 23 %.

| Case | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| 22 spread out, physics only | 1.37 | 1.38 | 1.35 |
| 22 spread out, physics + Python control | 1.21 | 1.26 | 1.21 |
| 22 colliding at once (worst case), physics only | 1.14 | 1.12 | 1.14 |

Same machine and date, version 0.2.3. The benchmark now also times the worst
case with control, and each case with 1 and with 4 MuJoCo worker threads
(`World(threads=4)`; results are bit-identical to 1 thread). CPU load before
the runs about 23 %, and the numbers moved a lot between runs.

| Case | 1 thread (runs 1, 2, 3) | 4 threads (runs 1, 2, 3) |
|---|---|---|
| 22 spread out, physics only | 1.37, 1.27, 1.33 | 1.72, 1.48, 1.31 |
| 22 spread out, physics + control | 1.23, 1.30, 1.28 | 1.55, 1.34, 1.31 |
| 22 colliding, physics only | 1.10, 0.95, 1.03 | 1.35, 1.26, 1.26 |
| 22 colliding, physics + control | 0.98, 0.93, 0.94 | 1.18, 0.94, 1.02 |

Reading: spread out is real time with margin. The worst case with control is
NOT reliably real time: just under 1.0 on one thread, about 1.0 to 1.2 with
four. Threads help 0 to 25 %. Repeat on an idle PC before trusting any of it.

## Known gaps

- No knuckleball and no reverse Magnus effect at low speed.
- Spin decay in the air has no measured source yet.
- The ball flattens in the physics but is still drawn as a perfect sphere, so
  hard contacts look like overlap for a few milliseconds.
- The net is a set of damped invisible walls, not cloth. Its side and top
  walls start 23 cm behind the goal line, which leaves a slot about one ball
  wide behind the posts and bar. A ball can only reach it after the referee
  has already ruled (goal or out), but it can look odd.
- Joint torque limits are first estimates, not measurements.
- Friction and turf are uniform across the pitch.

## Sources

1. FIFA Quality Programme for Football Turf, Handbook of Requirements, 2015.
2. FIFA Quality Programme for Footballs, Testing Manual, 2018.
3. Shinkai et al., ball impact in instep kicking, PubMed 19276844.
4. Carre et al., https://eprints.whiterose.ac.uk/11156/1/paper_2.pdf
5. Goff et al., https://eprints.whiterose.ac.uk/id/eprint/98035/
