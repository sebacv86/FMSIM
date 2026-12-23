# Known bugs and rule conflicts

Open items only. Move an item to `CHANGELOG.md` when it is fixed.

## Conflicts with the golden rules (lab experiments)

- **B1. Ball teleported mid-run.** `experiments.balance` calls `place_ball` at
  3.2 s to throw a ball at the player. This breaks golden rule 2. Fix: launch
  it with the mechanical boot instead. Waiting for Sebastian's OK.
- **B2. Shove applied by code.** `experiments._push` puts an external force on
  the thorax, standing in for an opponent. Acceptable only until players move.
- **B3. Charge set by code.** `experiments.crowd` writes player velocities
  directly at 0.5 s. Acceptable only until players move.

## Other

- **B4.** `render_video.py` writes still frames to `/tmp/`, which does not
  exist on Windows. Video output itself is unaffected.
