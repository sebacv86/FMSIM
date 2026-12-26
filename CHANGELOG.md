# Changelog

## 0.5.4 - 2026-12-25

- Boots grip the turf. A running player's supporting foot now stays where it
  lands: sliding went from 0.9 to 0.1 m/s at 3.5 m/s and from 2.3-2.8 to
  0.3-0.6 m/s sprinting (B18). Each boot is planted at the spot where it
  really touches down, and the legs carry half the body weight.
- The grip of the boots counts as part of the ground push: body motors plus
  boots together stay within the human limits. Sprint times are unchanged
  (20 m in 4.9 s).
- Worse: hard shots. Above 12 m/s the kicking boot now scuffs the turf and
  loses speed (B20). Passes and the 12 m/s demo shot are unchanged.
- Cost: 22 players moving run about 10 % slower than in 0.5.3.
- `calibrate_kick.py` no longer stops at the limit stored by its last run.

## 0.5.3 - 2026-12-25

- The project is now called FMClaude (was FMSIM). The Python package moved
  from `fmsim/` to `fmclaude/`. No change in behaviour.

## 0.5.2 - 2026-12-25

- Players kick a ball that still rolls (up to 1 m/s): the swing is aimed at
  where the ball will be when the boot arrives. The passing drill gave 10
  clean passes out of 10 in 60 s (about 6 s each, was 7).
- Passing drill: a player who misses or scuffs the ball plays it again.
- Tried and dropped: dribbling with touches on the run (B22), and two ways of
  reducing foot skating (B18).

## 0.5.1 - 2026-12-25

- 22 simplified players now run faster than real time: 1.2 x measured (was
  0.6 x). The controller does its sums with plain numbers and writes each
  group of motors in one go. Behaviour is unchanged.
- Passes stay low: the boot meets the ball nearer its centre. A 12 m pass
  rises about 0.3 m (was 0.8 m).
- The receiver gives way as the ball arrives, which takes the pace off it, so
  it stays close. Four passes out of four in the drill.
- Stronger swing: top ball speed 19 m/s (was 16). Above about 12 m/s the
  result is still erratic (B20).

## 0.5.0 - 2026-12-25

- Golden rule 3 changed by Sebastian: declared, minimal aids instead of none.
  No rented GPU, no AI training.
- New simplified player, `fmclaude/athlete.py`. The pelvis is driven by four
  motors capped at human limits (6 m/s2, 7.5 m/s top speed) and never falls.
  Legs follow a stepping pattern with the supporting foot planted; arms swing,
  the trunk leans, the head follows the ball.
- Kicks are still a real leg hitting a free ball. The foot speed is chosen from
  a measured table (`calibrate_kick.py`), so passes arrive: ball speed 1.3 to
  16 m/s, direction within 1 degree in the tests.
- Experiments 12 to 14 use the new player: sprint between marks, run and shoot
  (goal given by the referee), five passes in a row between two players. The
  earlier self-balancing player moved to 15 to 17.
- Measured: 20 m from rest in 4.9 s; 22 players moving run at 0.6 x real time
  (see B17).

## 0.4.0 - 2026-12-23

- Players move. `fmclaude/gait.py` is a hand-written walking and jogging
  controller: joint torques only, nothing pushes or holds the player.
- `fmclaude/player.py`: orders on top of it. `go_to(point)`, `kick_to(target)`,
  `stand()`. The player turns, walks or jogs, stops, gets behind the ball and
  kicks it with either foot.
- Lab: experiments 12 (jog between two marks), 13 (walk to the ball and shoot
  at goal; the referee gives the goal) and 14 (two players pass to each other).
  The overlay shows what each player is doing.
- `tune_gait.py` and `tune_kick.py`: the automatic search that found the
  numbers in `fmclaude/gaits.json`.
- Two new tests (29 in total). Measured results and limits in PHYSICS.md,
  open defects B10 to B16 in BUGS.md. This is a stand-in until the learned
  controller of PLAN.md step 3: no real running yet (top speed about 2.5 m/s).

## 0.3.0 - 2026-12-23

- Air drag: the drag crisis moves from 7.6 m/s to 12.4 m/s, following full
  size ball measurements instead of a scale model. Balls between about 8 and
  15 m/s now slow down more: medium passes travel 8 to 15 % less. Fast shots
  and slow rolls are unchanged. Sources and before/after table in PHYSICS.md.
- One new test for the drag curve (27 in total).

## 0.2.3 - 2026-12-23

- `World(threads=n)` / `World.use_threads(n)`: MuJoCo worker threads. Same
  results bit for bit, 0 to 25 % faster with 22 players. The lab uses 4.
- Benchmark: adds the worst case with control and compares 1 and 4 threads.
- Lab: advances by real elapsed time. Before, a slow frame (goal net in view,
  22 players) made the whole experiment run in slow motion.

## 0.2.2 - 2026-12-23

- Standing balance: one controller drives all players and reads the state once
  per step. Results are bit-identical; 22 players with control went from 0.85 x
  to 1.2 x real time on the Ryzen 7 3700X.
- `render_video.py` writes its still frames to the system temp folder, so it
  also works on Windows (B4).

## 0.2.1 - 2026-12-23

- Experiment 5 (balance): the ball no longer appears in mid-air with a set
  velocity. It rests on the turf and the mechanical boot kicks it at the
  player. Fixes B1.

## 0.2.0 - 2026-12-23

- Pitch geometry follows Law 1: every line lies inside the area it bounds,
  outer edge on the 105 x 68 m limit. Goalposts stand on the goal line and are
  as wide as it. Goals and nets moved 6 cm inwards.
- Net side and top walls now start 23 cm behind the goal line. Before, a ball
  passing just wide of a post or just over the bar bounced off an invisible
  wall back into play.
- New `fmclaude/referee.py`: read-only automatic referee. Goal, throw-in, corner,
  goal kick (whole ball over the line, ground or air), last touch from real
  contacts, clock, two halves, score, who restarts.
- New `fmclaude/restart.py`: the single, temporary function that puts a dead ball
  back on its spot.
- Lab: score, clock and last decision on screen. Experiments 7 to 11 show
  goal, throw-in, corner, goal kick and a ball that stays on the line.
- 12 new tests (26 in total, about 13 s).

## 0.1.0 - 2026-12-23

First version under version control.

- Ball: drag, Magnus, turf bounce and roll, tuned to FIFA test ranges.
- Pitch with markings, goals with frame and net walls.
- Articulated player prototype (18 segments) with temporary standing balance.
- Interactive lab with six experiments, video renderer and benchmark.
- 14 acceptance tests, verified on Windows 11 with Python 3.14 and MuJoCo 4.2.0.
