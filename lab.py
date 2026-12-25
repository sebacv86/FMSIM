"""Interactive physics lab (MuJoCo viewer).

    python lab.py          menu
    python lab.py 3        open experiment 3

Keys in the window: SPACE pause, ENTER restart, RIGHT advance 10 ms while
paused, DOWN / UP slower / faster. Mouse: drag to orbit, wheel to zoom.
Double-click a body, then Ctrl + right-drag pushes it. Rendering options in the
left panel show contacts, forces, joints and centre of mass.
"""
import sys
import time

import mujoco
import mujoco.viewer

from fmclaude import experiments as X
from fmclaude.draw import sun_over, trail

SPACE, ENTER, RIGHT, DOWN, UP = 32, 257, 262, 264, 265
THREADS = 4


def run(make):
    state = {"pause": False, "restart": True, "advance": 0, "speed": 1.0}

    def key(k):
        if k == SPACE:
            state["pause"] = not state["pause"]
        elif k == ENTER:
            state["restart"] = True
        elif k == RIGHT:
            state["advance"] += 10
        elif k in (DOWN, UP):
            state["speed"] = min(2.0, max(0.05, state["speed"] * (0.5 if k == DOWN else 2.0)))

    e = make()
    e.world.use_threads(THREADS)        # the window keeps this data across restarts
    state["speed"] = e.speed
    model, data = e.world.model, e.world.data
    print(f"\n{e.title}\nESPACIO pausa | ENTER reinicia | FLECHA DERECHA avanza | ABAJO/ARRIBA velocidad")
    with mujoco.viewer.launch_passive(model, data, key_callback=key) as v:
        look, v.cam.distance, v.cam.azimuth, v.cam.elevation = e.camera(e.world)
        v.cam.lookat[:] = look
        sun_over(model, data, look)
        real, ghost, pushed = [], [], 0
        owed, tick = 0.0, time.perf_counter()
        while v.is_running():
            # Advance by the real time that passed, so a slow frame does not
            # turn into slow motion. Capped: a long stall is not caught up.
            now = time.perf_counter()
            owed += min(now - tick, 0.05) * state["speed"]
            tick = now
            with v.lock():
                if state["restart"]:
                    # Rebuild, then reuse the model and data the window already shows.
                    e = make()
                    mujoco.mj_copyData(data, model, e.world.data)
                    e.world.model, e.world.data = model, data
                    real, ghost, state["restart"] = [], [], False
                if pushed:
                    data.xfrc_applied[pushed] = 0
                pushed = v.perturb.select if v.perturb.active and v.perturb.select > 0 else 0
                if pushed:                              # push with the mouse
                    mujoco.mjv_applyPerturbForce(model, data, v.perturb)
                dt = model.opt.timestep
                n = state["advance"] if state["pause"] else int(owed / dt)
                owed = 0.0 if state["pause"] else owed - n * dt
                state["advance"] = 0
                e.step(n)
                if n:
                    real.append(e.world.ball_pos)
                    if e.ghost:
                        ghost.append(e.ghost.ball_pos)
                v.user_scn.ngeom = 0
                trail(v.user_scn, real[-300:], (1, 0.85, 0.1, 0.8))
                trail(v.user_scn, ghost[-300:], (1, 0.3, 0.2, 0.5))
                left, right = [], []
                if e.referee:                           # score, clock, last decision
                    left += ["Marcador", "Decision", "Pelota"]
                    right += list(e.referee.scoreboard())
                for p in e.players:                     # what each player is doing
                    left.append(p.prefix.strip("_").upper())
                    right.append("EN EL PISO" if p.fallen else f"{p.note}  {p.speed:.1f} m/s")
            if left:
                v.set_texts((mujoco.mjtFontScale.mjFONTSCALE_250, mujoco.mjtGridPos.mjGRID_TOPRIGHT,
                             "\n".join(left), "\n".join(right)))
            v.sync()
            time.sleep(max(0.0, 1 / 60 - (time.perf_counter() - tick)))


def main():
    pick = sys.argv[1] if len(sys.argv) > 1 else None
    while True:
        if pick is None:
            print("\nLaboratorio de fisica")
            print("  1 Pique   2 Rodada   3 Tiro libre   4 Travesano   5 Equilibrio   6 22 cuerpos")
            print("  Reglamento:  7 Gol   8 Lateral   9 Corner   10 Saque de arco   11 Pisa la linea")
            print("  Movimiento:  12 Correr   13 Patear al arco   14 Pases")
            print("  Version anterior (sin ayudas):  15 Trote   16 Tiro   17 Pases")
            print("  0 Salir")
            pick = input("> ").strip()
        if pick in ("0", ""):
            return
        if pick in X.ALL:
            run(X.ALL[pick])
        else:
            print("Opcion invalida")
        pick = None


if __name__ == "__main__":
    main()
