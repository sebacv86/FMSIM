# Known bugs and rule conflicts

Open items only. Move an item to `CHANGELOG.md` when it is fixed.

## Conflicts with the golden rules (lab experiments)

- **B8. The mechanical boot is placed by code.** `World.aim_striker` teleports
  the boot behind the ball and sets its speed; it has no gravity and ignores
  the ground. It is an initial condition, the ball itself is only ever struck.
  Goes away when players kick with their own leg (step 4).
- **B2. Shove applied by code.** `experiments._push` puts an external force on
  the thorax, standing in for an opponent. Acceptable only until players move.
- **B3. Charge set by code.** `experiments.crowd` writes player velocities
  directly at 0.5 s. Acceptable only until players move.

## Referee (first version)

- **B5.** Not detected yet: fouls, handball, cards, offside, wrong taker,
  double touch, goal straight from a throw-in. Reserved in
  `Referee._offences`; needs moving players.
- **B6.** No added time, no drop ball, no corner flags.
- **B7.** If nobody touched the ball before it went out, the restart is a
  goal kick, or a throw-in for the team defending that half. Arbitrary.

## Performance

- **B9.** 22 players all colliding, with control, run at about 0.95 x on one
  thread and 1.0 to 1.2 x on four: not reliably real time. Spread out is fine
  (1.3 x or more). A learned controller will cost more than the current one.
  Measurements were taken on a busy PC and are noisy. See PHYSICS.md.
