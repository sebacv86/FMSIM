"""Ball trails drawn into a MuJoCo scene."""
import mujoco
import numpy as np


def trail(scene, points, rgba, size=0.025):
    for p in points:
        if scene.ngeom >= scene.maxgeom:
            return
        mujoco.mjv_initGeom(scene.geoms[scene.ngeom], mujoco.mjtGeom.mjGEOM_SPHERE,
                            np.array([size, 0, 0]), np.asarray(p, dtype=float), np.eye(3).ravel(),
                            np.asarray(rgba, dtype=np.float32))
        scene.ngeom += 1


def sun_over(model, data, lookat):
    """Keep the shadow map centred on what the camera is looking at."""
    i = model.light("sun").id
    d = model.light_dir[i]
    pos = [lookat[k] - d[k] * 25 for k in range(3)]
    model.light_pos[i] = pos
    data.light_xpos[i] = pos
