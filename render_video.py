"""Render every experiment to an mp4. Usage: python render_video.py [out.mp4]"""
import sys
import tempfile
from pathlib import Path

import cv2
import imageio
import mujoco

from fmclaude import experiments as X
from fmclaude.draw import sun_over, trail

W, H, FPS = 1280, 720, 30


def render(make, writer, still=None):
    e = make()
    r = mujoco.Renderer(e.world.model, H, W, max_geom=8000)
    r.scene.flags[mujoco.mjtRndFlag.mjRND_SHADOW] = 1
    cam, dt = mujoco.MjvCamera(), e.world.model.opt.timestep
    a, b, frame = [], [], 0
    per = max(1, round(e.speed / FPS / dt))
    while e.world.data.time < e.duration:
        e.step(per)
        a.append(e.world.ball_pos)
        if e.ghost:
            b.append(e.ghost.ball_pos)
        look, cam.distance, cam.azimuth, cam.elevation = e.camera(e.world)
        cam.lookat[:] = look
        sun_over(e.world.model, e.world.data, look)
        r.update_scene(e.world.data, cam)
        trail(r.scene, a[-90:], (1, 0.85, 0.1, 0.8), 0.003 * cam.distance)
        trail(r.scene, b[-90:], (1, 0.2, 0.15, 0.7), 0.003 * cam.distance)
        img = r.render().copy()
        cv2.rectangle(img, (0, H - 58), (W, H), (18, 22, 30), -1)
        note = e.title + ("" if e.speed == 1 else f"  (camara lenta x{e.speed})")
        cv2.putText(img, note, (24, H - 21), cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), 1, cv2.LINE_AA)
        if e.ghost:
            cv2.putText(img, "amarillo: real   rojo: sin aire", (W - 420, H - 21), cv2.FONT_HERSHEY_DUPLEX,
                        0.65, (255, 210, 90), 1, cv2.LINE_AA)
        writer.append_data(img)
        if still and frame in still:
            cv2.imwrite(str(Path(tempfile.gettempdir()) / f"{make.__name__}_{frame}.jpg"), img[:, :, ::-1])
        frame += 1
    r.close()
    print(make.__name__, frame, "frames", flush=True)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "demo.mp4"
    with imageio.get_writer(out, fps=FPS, quality=7, macro_block_size=8) as w:
        for make in X.ALL.values():
            render(make, w, still=(20, 45, 75, 110, 180))
