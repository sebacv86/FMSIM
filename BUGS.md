# Known bugs and rule conflicts

Open items only. Move an item to `CHANGELOG.md` when it is fixed.

## Conflicts with the golden rules (lab experiments)

- **B8. The mechanical boot is placed by code.** `World.aim_striker` teleports
  the boot behind the ball and sets its speed; it has no gravity and ignores
  the ground. It is an initial condition, the ball itself is only ever struck.
  Still used by the ball and referee experiments. Players now kick with their
  own leg (experiments 13 and 14), so those experiments can move over.
- **B2. Shove applied by code.** `experiments._push` puts an external force on
  the thorax, standing in for an opponent. Acceptable only until players move.
- **B3. Charge set by code.** `experiments.crowd` writes player velocities
  directly at 0.5 s. Acceptable only until players move.

## Movement (hand-written, temporary)

- **B10. No real running.** Top speed is about 2.5 m/s in a straight line (a
  jog, 3.5 short steps per second). A search for a 3.6 m/s gait stayed upright
  but went no faster, so it was left out. A footballer sprints at 8 to 9 m/s.
  Whether there is a flight phase was not measured reliably.
- **B11. Slow to stop and to turn.** It needs about 3 m to stop from a jog and
  ends 0.4 to 0.7 m past the point it was sent to. It turns on the spot at
  about 1 rad/s. Getting behind a ball and kicking it takes 15 s on average.
- **B12. Kick power is not controlled.** The ball leaves at 4 to 22 m/s (10 on
  average) depending on where the foot meets it. Direction is good: 3 degrees
  of error on average. So passes are often too long or too short.
- **B13. No first touch.** A player waits for the ball to slow below 1 m/s and
  then walks to it. No trapping, dribbling or moving to meet a pass.
- **B14. Cannot get up.** A player that falls stays down. Falls were 0 in 28
  runs and 0 in 28 kicks, but these players were alone: nobody pushed them.
- **B15. Drifts while waiting.** A waiting player steps on the spot and slides
  back about 3 cm per second. It also sometimes nudges the ball while lining
  up (2 of 28 kicks).
- **B16. Looks stiff.** Short quick steps, little arm and trunk motion. This is
  what the learned controller of PLAN.md step 3 is meant to replace.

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

## Simplified player (version 0.5.0)

- **B17. Fixed in 0.5.1.** 22 simplified players moving: 1.2 x real time
  (was 0.6 x). Not measured with all 22 kicking or colliding.
- **B18. Feet skate when running.** Mean speed of the supporting boot over the
  turf: 0.19 m/s walking, 0.8 m/s at 4.5 m/s, 1.2 m/s sprinting. The legs lag
  behind their targets and the stride is longer than the leg can reach.
- **B19. Players cannot fall.** The pelvis is held upright. Trips, tackles and
  getting up are not modelled. Replaces B14 for this player.
- **B20. Hard shots are erratic.** Up to about 12 m/s the ball does what was
  asked. Above that the leg cannot follow its path: the same order can give 14
  to 19 m/s and anything from a low drive to a 7 m lob. Top speed 19 m/s (a
  real shot is 25 to 30). No control of height or spin.
- **B21. Receiving is basic.** The receiver gives way to the ball and then waits
  for it to stop before playing it: about 7 s per pass. Checked on four passes
  only. No first-time pass, no control with the chest or thigh.
- **B22. Kicks only from standing.** The player stops, lines up, then swings.
  No kick on the run, no dribbling, no first-time pass.
- **B23. Human limits are estimates.** Acceleration, braking, cornering and
  turning caps in `athlete.json` were set by judgement, not from a verified
  source. Body speed wobbles about 0.5 m/s around the cap as the legs swing.
- **B24. Video caption.** `render_video.py` says "camara lenta" for speeds
  above 1.
