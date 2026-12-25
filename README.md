# FMSIM: football match simulator, stage 1

Physics-first match engine. MuJoCo solves bodies and contacts; ball
aerodynamics and turf drag are our own code.

## Run (Windows)

- `laboratorio.bat`: interactive lab. The first run installs the libraries.
- `medir_rendimiento.bat`: checks whether this PC runs 22 bodies in real time,
  with 1 and with 4 threads. Close everything else first.

Other systems: `pip install -r requirements.txt`, then `python lab.py`,
`python benchmark.py`, `python -m pytest tests`.

## Layout

| File | Purpose |
|---|---|
| `fmsim/ball.py` | Ball constants, drag, Magnus force, grass drag |
| `fmsim/world.py` | Pitch, goals, contact settings, simulation step |
| `fmsim/humanoid.py` | Player body: segments, joints, torque limits |
| `fmsim/balance.py` | Hand-written standing balance (temporary) |
| `fmsim/athlete.py`, `fmsim/athlete.json` | Simplified player: driven body, animated legs, real kick |
| `fmsim/gait.py`, `fmsim/player.py`, `fmsim/gaits.json` | Earlier self-balancing player (kept for reference) |
| `fmsim/referee.py` | Automatic referee: reads the simulation, never writes |
| `fmsim/restart.py` | Temporary: puts a dead ball back on its spot |
| `fmsim/experiments.py` | Lab experiments: six physics, five laws of the game, three movement |
| `lab.py`, `render_video.py`, `benchmark.py`, `tune_gait.py`, `tune_kick.py` | Tools |
| `AGENTS.md` | Working rules for AI agents and full layout |
| `CHANGELOG.md`, `BUGS.md` | Version history and known defects |
| `PLAN.md` | Golden rules and roadmap (Spanish) |
| `PHYSICS.md` | Sources, calibration and known gaps |
