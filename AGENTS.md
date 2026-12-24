# AGENTS.md

Rules for any AI agent (Claude, ChatGPT/Codex) working on FMSIM, an 11 v 11
football simulator where physics rules. FMSIM is independent of GBA3: never
copy code or rules from it.

Read first: `PLAN.md` (golden rules and roadmap), `PHYSICS.md` (calibration
and known gaps), `README.md`.

## Working rules

1. The golden rules in `PLAN.md` win. If a task contradicts them, stop and ask
   Sebastian.
2. The ball and the players move only through forces and contacts. No magnets,
   no balance aids, no teleporting while the ball is in play.
3. Never change the physical calibration to make a test pass. If a test fails,
   find the cause and report it.
4. Code, comments and technical docs in English. `PLAN.md` and messages to
   Sebastian in Spanish, short and simple.
5. Add tests only when needed, and keep them fast. The whole suite must stay
   short (about 10 to 20 seconds).
6. Nothing is "done" until it is verified. Report what does not work too.
7. Each task goes on its own branch `claude/<topic>`. Do not merge into `main`
   without Sebastian's OK.
8. Record user-visible changes in `CHANGELOG.md` and known defects in `BUGS.md`.

Not yet: AI training, Godot, comparison with Jolt, tactics.

## Run

Windows: `laboratorio.bat` (lab), `medir_rendimiento.bat` (benchmark). Both
create `.venv` on first use.

    .venv\Scripts\python -m pytest tests
    .venv\Scripts\python lab.py [experiment]
    .venv\Scripts\python benchmark.py

## Layout

| Path | Purpose |
|---|---|
| `fmsim/ball.py` | Ball constants, drag, Magnus force, grass drag |
| `fmsim/world.py` | Pitch, goals, contact settings, simulation step |
| `fmsim/humanoid.py` | Player body: segments, joints, torque limits |
| `fmsim/balance.py` | Hand-written standing balance (temporary) |
| `fmsim/gait.py` | Hand-written walking, jogging and kicking controller (temporary) |
| `fmsim/player.py` | Motor skills on top of the gait: go to a point, turn, kick at a target |
| `fmsim/gaits.json` | Tuned numbers for the gait and the kick (written by the tuners) |
| `fmsim/referee.py` | Automatic referee: reads the simulation, never writes |
| `fmsim/restart.py` | Temporary: puts a dead ball back on its spot |
| `fmsim/experiments.py` | Lab experiments, shared by lab, video and tests |
| `fmsim/draw.py` | Ball trails and light helper for the viewer |
| `lab.py` | Interactive lab (MuJoCo viewer) |
| `render_video.py` | Renders every experiment to an mp4 |
| `benchmark.py` | Real-time check with 22 bodies |
| `tune_gait.py`, `tune_kick.py` | Automatic search for the numbers in `gaits.json` (slow, not a test) |
| `tests/` | Acceptance tests (pytest) |
| `PLAN.md` | Golden rules and roadmap (Spanish) |
| `PHYSICS.md` | Sources, calibration, benchmark results, known gaps |
| `CHANGELOG.md` | Version history |
| `BUGS.md` | Known defects and rule conflicts |
