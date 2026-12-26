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

- Drag: 0.5 below about 10 m/s, 0.2 above about 15 m/s, centred on 12.4 m/s.
  This is the wind tunnel curve for a full-size 32-panel ball [6] as fitted
  and plotted in [5] (fig. 5). Up to version 0.2.3 the drop sat at 6 to 9 m/s,
  from [4], which measured a 66 mm scale model and a 140 mm mini ball. Full
  size evidence agrees on the later drop: [5] takes drag as constant only
  above about 14 m/s and measured 0.17 from trajectories at 15.6 to 19.3 m/s.
- The end values stay at 0.5 and 0.2: [4] gives 0.5 and 0.2 to 0.22, [5] and
  [6] about 0.46 and 0.17. Modern balls differ from each other by this much.
- Magnus: 0.32 at spin parameter 0.43 [4], 0.35 at 0.5 [5].
- Spin lift still fades out below about 7.6 m/s, not at the new drag crisis:
  [5] (fig. 3b) measured lift 0.36 at about 10 m/s with spin parameter 1.0.
  How lift behaves between 7 and 12 m/s at low spin is not settled by these
  sources.

Effect of moving the drag crisis (same launch, before -> after):

| Launch | Total distance | Time to 20 m |
|---|---|---|
| Ground pass, 10 m/s | 29.8 -> 27.5 m | 2.90 -> 3.26 s |
| Ground pass, 12 m/s | 38.9 -> 34.3 m | 2.12 -> 2.37 s |
| Ground pass, 15 m/s | 55.9 -> 47.5 m | 1.56 -> 1.61 s |
| Lofted, 14 m/s at 25 degrees | 34.5 -> 31.7 m | 2.22 -> 2.58 s |
| Lofted, 20 m/s at 30 degrees | 56.4 -> 54.9 m | 1.30 -> 1.30 s |
| Long ball, 28 m/s at 35 degrees | 80.1 -> 78.7 m | 0.99 -> 0.99 s |

Not checked against data: whether a 15 m/s ground pass really rolls 47 m.
That depends on the turf fit (FIFA roll test), not on the air.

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

## Movement (hand-written controller, version 0.4.0)

Method: a finite-state walking controller in the style of SIMBICON [7]. Every
joint is driven through its own actuator, so the peak torques of
`humanoid.py` apply. No external force acts on a player (checked by a test).
The numbers in `fmclaude/gaits.json` come from a cross-entropy search
(`tune_gait.py`, `tune_kick.py`) that runs the simulation on random courses.
No physical constant was changed for it.

Measured on one player alone, 28 runs each, different distances and directions:

| Check | Result |
|---|---|
| Go to a point 5 to 23 m away and stop, walking (up to 1.3 m/s) | 28 of 28 arrive, 0 falls |
| Same, jogging | 28 of 28 arrive, 0 falls, top speed 2.2 m/s (2.5 on a long straight) |
| Walk to a ball 1.5 to 6 m away and kick it at a random target | 28 of 28 clean kicks, 0 falls |
| Ball speed off the foot | 10.0 m/s on average, from 4.3 to 22.3 |
| Direction error | 3 degrees on average, all under 20 |
| Time from the order to the kick | 15 s on average |

Not measured: players pushing each other while moving, uneven starts, tired
players, flight phase. At 2.5 m/s this is a jog, not running.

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
4. Carre, Goodwill and Haake 2005 (scale models),
   https://eprints.whiterose.ac.uk/11156/1/paper_2.pdf
5. Goff and Carre 2012, https://eprints.whiterose.ac.uk/id/eprint/98035/
6. Asai et al., Fundamental aerodynamics of the soccer ball, Sports
   Engineering 10, 2007. Read only through the curve reproduced in [5].
7. Yin, Loken and van de Panne, SIMBICON: Simple Biped Locomotion Control,
   ACM Transactions on Graphics 26(3), 2007. Method only, written from memory
   of the paper; no code was copied.

## Simplified player (version 0.5.0, boots grip since 0.5.4)

Not physics: the pelvis is moved by four motors that replace the push of the
ground, and the pelvis cannot tilt. Physics: segment masses, joint torque
limits, body-to-body and boot-to-ball contacts, and (since 0.5.4) the grip of
the boots on the turf. The motors give the push asked for minus what the boots
already give, so the total stays within the limits below.

| Quantity | Value | Origin |
|---|---|---|
| Top speed | 7.5 m/s | estimate, not sourced |
| Forward acceleration | 6 m/s2 at rest, fading linearly to 0 at top speed | estimate |
| Braking / cornering | 6 / 5.5 m/s2 | estimate |
| Turning rate | 7 rad/s standing, 40 % of that at top speed | estimate |
| Sideways and backwards top speed | down to 50 % | estimate |
| Step rate | 1.6 + 0.35 v steps/s | estimate |
| Boot on turf | friction 1.0, no rolling or spin friction | estimate |
| Weight on the legs | half; the lift motor carries the rest | choice, not physics |
| Supporting boot sliding | 0.17 / 0.12 / 0.35 / 0.3-0.6 m/s at 1.4 / 3.5 / 5 / 7.5 m/s (measured, 0.5.4) | |
| 20 m from rest | 4.9 s (measured, 0.5.4) | |
| Kick: ball speed / foot speed | 1.2 to 1.4 up to 9 m/s foot speed (measured, 0.5.1) | |
| Kick: top ball speed | 17.7 m/s, travels 42 m (measured, 0.5.4; was 19.2); erratic above 12 m/s | |
| 22 players moving | 1.2 x real time (measured idle, 0.5.1); about 10 % slower in 0.5.4 (measured on a busy PC, side by side) | |
| Kick: direction error | under 1 degree from rest (measured, 6 kicks) | |
