"""Ball constants, aerodynamics and turf drag.

The ball is always a free rigid body. Nothing here moves it directly: this
module only returns forces and torques. Sources are listed in PHYSICS.md.
"""
import math

MASS = 0.430            # kg (Law 2 / FIFA Quality Pro: 0.420-0.445)
RADIUS = 0.1098         # m  (69 cm circumference)
INERTIA = 2.0 / 3.0 * MASS * RADIUS**2      # thin hollow sphere
PRESSURE = 0.8e5        # Pa, relative
AREA = math.pi * RADIUS**2
AIR_DENSITY = 1.2       # kg/m3, about 20 C at sea level

# Stiffness of a pressurised shell flattened by a distance x:
# contact area ~ 2*pi*R*x, so force ~ 2*pi*R*p*x. Contact depth in the
# simulation is therefore the real flattening of the ball, not clipping.
STIFFNESS = 2.0 * math.pi * RADIUS * PRESSURE

PILE_HEIGHT = 0.025     # m, grass blade height
GRASS_DRAG = 0.15       # N s/m at full immersion, tuned to the FIFA turf tests
SPIN_DECAY = 0.02       # dimensionless; NOT backed by a measurement yet


# Drag crisis of a full-size 32-panel ball: wind tunnel curve of Asai et al.
# (2007) as fitted and plotted by Goff & Carre (2012, fig. 5). The 1/3 scale
# model of Carre et al. (2005) put it at 6 to 9 m/s; real balls say 10 to 15.
CRISIS_SPEED, CRISIS_WIDTH = 12.4, 0.75     # m/s
# Spin lift fades out below this speed. Kept where the spinning-ball data of
# Carre et al. (2005) puts it: spin triggers turbulence earlier than no spin.
LIFT_ONSET_SPEED, LIFT_ONSET_WIDTH = 7.6, 0.5


def drag_coefficient(speed):
    """0.5 below the drag crisis, about 0.2 above it."""
    return 0.20 + 0.30 / (1.0 + math.exp((speed - CRISIS_SPEED) / CRISIS_WIDTH))


def lift_coefficient(speed, spin_parameter):
    """Magnus coefficient: saturates near 0.35 (Carre et al., Goff et al.).

    The reverse Magnus effect seen below the drag crisis is not modelled:
    lift simply fades out there.
    """
    turbulent = 1.0 / (1.0 + math.exp(-(speed - LIFT_ONSET_SPEED) / LIFT_ONSET_WIDTH))
    return 0.35 * (1.0 - math.exp(-spin_parameter / 0.175)) * turbulent


def air_wrench(v, w, wind=(0.0, 0.0, 0.0)):
    """Aerodynamic (force, torque) in world axes for velocity v and spin w."""
    x, y, z = v[0] - wind[0], v[1] - wind[1], v[2] - wind[2]
    speed = math.sqrt(x * x + y * y + z * z)
    if speed < 1e-6:
        return (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    q = 0.5 * AIR_DENSITY * AREA * speed * speed
    drag = -q * drag_coefficient(speed) / speed
    fx, fy, fz = drag * x, drag * y, drag * z
    # Only spin perpendicular to the flight direction produces side force.
    cx = w[1] * z - w[2] * y
    cy = w[2] * x - w[0] * z
    cz = w[0] * y - w[1] * x
    cross = math.sqrt(cx * cx + cy * cy + cz * cz)
    if cross > 1e-9:
        sp = RADIUS * cross / (speed * speed)
        lift = q * lift_coefficient(speed, sp) / cross
        fx, fy, fz = fx + lift * cx, fy + lift * cy, fz + lift * cz
    k = -q * RADIUS * SPIN_DECAY * RADIUS / speed
    return (fx, fy, fz), (k * w[0], k * w[1], k * w[2])


def grass_force(height, v):
    """Horizontal drag from the blades while the ball sits in the grass."""
    gap = height - RADIUS
    if gap >= PILE_HEIGHT:
        return (0.0, 0.0, 0.0)
    depth = min(1.0, (PILE_HEIGHT - gap) / PILE_HEIGHT)
    return (-GRASS_DRAG * depth * v[0], -GRASS_DRAG * depth * v[1], 0.0)
