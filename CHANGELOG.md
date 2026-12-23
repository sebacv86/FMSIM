# Changelog

## 0.2.1 - 2026-12-23 (branch claude/b1-botin, not merged)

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
- New `fmsim/referee.py`: read-only automatic referee. Goal, throw-in, corner,
  goal kick (whole ball over the line, ground or air), last touch from real
  contacts, clock, two halves, score, who restarts.
- New `fmsim/restart.py`: the single, temporary function that puts a dead ball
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
