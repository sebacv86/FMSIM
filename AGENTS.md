# AGENTS.md

Rules for any AI agent (Claude, ChatGPT/Codex) working on FMClaude, an 11 v 11
football simulator where physics rules. FMClaude is independent of GBA3: never
copy code or rules from it.

Read first: `PLAN.md` (golden rules and roadmap), `PHYSICS.md` (calibration
and known gaps), `README.md`.

## Working rules

1. The golden rules in `PLAN.md` win. If a task contradicts them, stop and ask
   Sebastian.
2. The ball moves only through forces and contacts: no magnets, no teleporting
   while it is in play. Players may use only the aids declared in `PLAN.md`
   ("Jugador simplificado"): root motors within human limits. Any new aid
   needs Sebastian's OK and a line in `PLAN.md`.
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

Not yet: Godot, comparison with Jolt, tactics. Never: AI training on rented GPUs.

## Run

Windows: `laboratorio.bat` (lab), `medir_rendimiento.bat` (benchmark). Both
create `.venv` on first use.

    .venv\Scripts\python -m pytest tests
    .venv\Scripts\python lab.py [experiment]
    .venv\Scripts\python benchmark.py

## Layout

| Path | Purpose |
|---|---|
| `fmclaude/ball.py` | Ball constants, drag, Magnus force, grass drag |
| `fmclaude/world.py` | Pitch, goals, contact settings, simulation step |
| `fmclaude/humanoid.py` | Player body: segments, joints, torque limits |
| `fmclaude/athlete.py` | Simplified player: driven body, animated legs, real kick. The one in use |
| `fmclaude/athlete.json` | Human limits and the measured kick tables |
| `calibrate_kick.py` | Measures the kick and rewrites the tables in `athlete.json` |
| `fmclaude/balance.py` | Hand-written standing balance (temporary) |
| `fmclaude/gait.py` | Earlier self-balancing controller (kept for reference, experiments 15 to 17) |
| `fmclaude/player.py` | Orders for the earlier controller |
| `fmclaude/gaits.json` | Tuned numbers for the gait and the kick (written by the tuners) |
| `fmclaude/referee.py` | Automatic referee: reads the simulation, never writes |
| `fmclaude/restart.py` | Temporary: puts a dead ball back on its spot |
| `fmclaude/experiments.py` | Lab experiments, shared by lab, video and tests |
| `fmclaude/draw.py` | Ball trails and light helper for the viewer |
| `lab.py` | Interactive lab (MuJoCo viewer) |
| `render_video.py` | Renders every experiment to an mp4 |
| `benchmark.py` | Real-time check with 22 bodies |
| `tune_gait.py`, `tune_kick.py` | Automatic search for the numbers in `gaits.json` (slow, not a test) |
| `tests/` | Acceptance tests (pytest) |
| `PLAN.md` | Golden rules and roadmap (Spanish) |
| `PHYSICS.md` | Sources, calibration, benchmark results, known gaps |
| `CHANGELOG.md` | Version history |
| `BUGS.md` | Known defects and rule conflicts |
