"""Articulated player: 1.80 m, 75 kg, 18 rigid segments.

Segment masses follow de Leva (1996). Peak joint torques are first estimates
for a trained adult and must be calibrated in the locomotion step.
"""
HEIGHT = 1.80
MASS = 75.0
HIP_Z = 0.93            # hip height when standing

# name: (peak torque N m, position gain, damping)
JOINTS = {
    "lumbar_y": (250, 900, 45), "lumbar_x": (200, 900, 45), "lumbar_z": (120, 400, 20),
    "thorax_y": (180, 700, 30), "thorax_x": (150, 700, 30), "thorax_z": (90, 300, 15),
    "neck_y": (40, 80, 4), "neck_x": (40, 80, 4), "neck_z": (20, 40, 2),
    "hip_y": (260, 700, 35), "hip_x": (170, 700, 35), "hip_z": (80, 250, 12),
    "knee": (250, 700, 30), "ankle_y": (190, 500, 20), "ankle_x": (60, 250, 8),
    "toe": (30, 60, 2),
    "shoulder_y": (90, 160, 8), "shoulder_x": (90, 160, 8), "shoulder_z": (50, 80, 4),
    "elbow": (75, 120, 5), "wrist": (12, 20, 1),
}


# Driven players (athlete.py): firmer leg tracking, same peak torques.
DRIVEN = {"hip_x": (2500, 80), "hip_z": (400, 15), "hip_y": (2500, 80), "knee": (1200, 30),
          "ankle_y": (300, 5), "ankle_x": (150, 3), "toe": (40, 1)}


def _joint(name, base, axis, lo, hi, prefix, scale, driven=False):
    torque, kp, kd = JOINTS[base]
    if driven and base in DRIVEN:
        kp, kd = DRIVEN[base]
    j = (f'<joint name="{prefix}{name}" axis="{axis}" range="{lo} {hi}" '
         f'armature="0.01" damping="0.5"/>')
    a = (f'<position name="{prefix}{name}" joint="{prefix}{name}" kp="{kp}" kv="{kd}" '
         f'forcerange="{-torque * scale} {torque * scale}"/>')
    return j, a


def build(prefix="", pos=(0, 0), yaw=0.0, shirt="0.85 0.15 0.15 1", strength=1.0, driven=False):
    """Return (body xml, actuator xml, exclusion xml) for one player.

    driven=False: free body that must balance on its own legs.
    driven=True: the pelvis slides over the pitch, stays upright and turns about
    the vertical; four motors on it stand in for the push of the ground (see
    `athlete.py`). The starting yaw is then set by the world, not here.
    """
    act = []
    if driven:
        root = "".join(f'<joint name="{prefix}root_{n}" type="{t}" axis="{a}" armature="0" damping="0"/>'
                       for n, t, a in (("x", "slide", "1 0 0"), ("y", "slide", "0 1 0"),
                                       ("z", "slide", "0 0 1"), ("yaw", "hinge", "0 0 1")))
        act += [f'<motor name="{prefix}root_{n}" joint="{prefix}root_{n}"/>' for n in ("x", "y", "z", "yaw")]
        turn0 = ""
    else:
        root, turn0 = f'<freejoint name="{prefix}root"/>', f' euler="0 0 {yaw}"' 
    m = lambda pct: f'mass="{MASS * pct / 100:.4f}"'
    skin, shorts = "0.85 0.65 0.5 1", "0.95 0.95 0.95 1"

    def J(name, axis, lo, hi, base=None):
        j, a = _joint(name, base or name, axis, lo, hi, prefix, strength, driven)
        act.append(a)
        return j

    def limb(s):
        """One leg; s is +1 for left, -1 for right."""
        n = "l_" if s > 0 else "r_"
        roll = (-45, 25) if s > 0 else (-25, 45)
        # x axis sign: positive rolls the leg towards -y
        turn = (-35, 45) if s > 0 else (-45, 35)
        return f'''
<body name="{prefix}{n}thigh" pos="0 {s * 0.09} -0.04">
 {J(n + "hip_x", "-1 0 0", -roll[1], -roll[0], "hip_x")}
 {J(n + "hip_z", "0 0 1", *turn, "hip_z")}
 {J(n + "hip_y", "0 -1 0", -30, 125, "hip_y")}
 <geom name="{prefix}{n}thigh" class="flesh" type="capsule" fromto="0 0 -0.05 0 0 -0.36" size="0.072" {m(14.16)} rgba="{shorts}"/>
 <body name="{prefix}{n}shank" pos="0 0 -0.43">
  {J(n + "knee", "0 1 0", 0, 145, "knee")}
  <geom name="{prefix}{n}shank" class="flesh" type="capsule" fromto="0 0 -0.03 0 0 -0.35" size="0.05" {m(4.33)} rgba="{shirt}"/>
  <body name="{prefix}{n}foot" pos="0 0 -0.43">
   {J(n + "ankle_y", "0 -1 0", -45, 25, "ankle_y")}
   {J(n + "ankle_x", "1 0 0", -25, 25, "ankle_x")}
   <geom name="{prefix}{n}foot" class="boot" type="box" pos="0.045 0 -0.04" size="0.105 0.043 0.03" {m(1.07)}/>
   <body name="{prefix}{n}toes" pos="0.15 0 -0.045">
    {J(n + "toe", "0 -1 0", -20, 50, "toe")}
    <geom name="{prefix}{n}toes" class="boot" type="box" pos="0.032 0 0" size="0.032 0.041 0.025" {m(0.30)}/>
   </body>
  </body>
 </body>
</body>'''

    def arm(s):
        n = "l_" if s > 0 else "r_"
        out = (-20, 170) if s > 0 else (-170, 20)
        return f'''
<body name="{prefix}{n}upper_arm" pos="0 {s * 0.20} 0.20">
 {J(n + "shoulder_x", "1 0 0", *out, "shoulder_x")}
 {J(n + "shoulder_y", "0 -1 0", -60, 170, "shoulder_y")}
 {J(n + "shoulder_z", "0 0 1", -80, 80, "shoulder_z")}
 <geom name="{prefix}{n}upper_arm" class="flesh" type="capsule" fromto="0 {s * 0.02} -0.02 0 {s * 0.02} -0.25" size="0.043" {m(2.71)} rgba="{shirt}"/>
 <body name="{prefix}{n}forearm" pos="0 {s * 0.02} -0.30">
  {J(n + "elbow", "0 -1 0", 0, 145, "elbow")}
  <geom name="{prefix}{n}forearm" class="flesh" type="capsule" fromto="0 0 -0.03 0 0 -0.22" size="0.035" {m(1.62)} rgba="{skin}"/>
  <body name="{prefix}{n}hand" pos="0 0 -0.27">
   {J(n + "wrist", "0 -1 0", -60, 60, "wrist")}
   <geom name="{prefix}{n}hand" class="flesh" type="capsule" fromto="0 0 -0.03 0 0 -0.14" size="0.03" {m(0.61)} rgba="{skin}"/>
  </body>
 </body>
</body>'''

    body = f'''
<body name="{prefix}pelvis" pos="{pos[0]} {pos[1]} {HIP_Z + 0.04}"{turn0}>
 {root}
 <geom name="{prefix}pelvis" class="flesh" type="capsule" fromto="0 -0.07 0 0 0.07 0" size="0.095" {m(11.17)} rgba="{shorts}"/>
 {limb(1)}{limb(-1)}
 <body name="{prefix}abdomen" pos="0 0 0.09">
  {J("lumbar_y", "0 1 0", -25, 65)}{J("lumbar_x", "1 0 0", -30, 30)}{J("lumbar_z", "0 0 1", -20, 20)}
  <geom name="{prefix}abdomen" class="flesh" type="capsule" fromto="0 -0.05 0.08 0 0.05 0.08" size="0.095" {m(16.33)} rgba="{shirt}"/>
  <body name="{prefix}thorax" pos="0 0 0.18">
   {J("thorax_y", "0 1 0", -15, 30)}{J("thorax_x", "1 0 0", -20, 20)}{J("thorax_z", "0 0 1", -30, 30)}
   <geom name="{prefix}thorax" class="flesh" type="capsule" fromto="0 -0.075 0.14 0 0.075 0.14" size="0.115" {m(15.96)} rgba="{shirt}"/>
   <body name="{prefix}head" pos="0 0 0.29">
    {J("neck_y", "0 1 0", -45, 45)}{J("neck_x", "1 0 0", -35, 35)}{J("neck_z", "0 0 1", -70, 70)}
    <geom name="{prefix}head" class="flesh" type="ellipsoid" pos="0.01 0 0.145" size="0.095 0.078 0.125" {m(6.94)} rgba="{skin}"/>
   </body>
   {arm(1)}{arm(-1)}
  </body>
 </body>
</body>'''
    ex = [("pelvis", "thorax"), ("abdomen", "l_thigh"), ("abdomen", "r_thigh"),
          ("abdomen", "l_upper_arm"), ("abdomen", "r_upper_arm"), ("abdomen", "head"),
          ("l_shank", "l_toes"), ("r_shank", "r_toes")]
    exclude = "".join(f'<exclude body1="{prefix}{a}" body2="{prefix}{b}"/>' for a, b in ex)
    return body, "".join(act), exclude
