# Character system

`stickman` is the first rig (`characters/`). A character is a persistent identity declared once in
`characters`; entities instantiate it. Proportions never change between frames or scenes.

## Skeleton

Side-view, 2D, forward kinematics (`skeleton.py`). Body units: standing height **1.0**, `x` toward the
facing direction, `y` up, origin on the floor.

| Bone | Length | Joints |
|------|--------|--------|
| thigh / shin | 0.24 / 0.25 (+0.02 ankle height) | hip, knee, ankle, toe (0.07) |
| torso | 0.30 | hip, shoulder (92% up), chest |
| neck | 0.035 | neck base, head |
| head radius | 0.0775 | head centre |
| upper arm / forearm | 0.16 / 0.15 | shoulder, elbow, hand |

`Appearance` scales the figure (`body_scale`), the head (`head_scale`) and the limbs (`limb_length`);
`stroke_width` overrides the style's line weight. There are near and far limbs; far limbs draw behind
with a lighter line (`far_limb_alpha`).

A `Pose` is joint angles in degrees: `lean`, `neck`, `head`, `shoulder_n/f`, `elbow_n/f`, `hip_n/f`,
`knee_n/f`, `root_dy`. Limbs are measured from straight down, positive toward the facing direction.
`solve(pose, props, hip_dx)` returns joint positions and **rests the lowest foot on the floor** (ground
solve), so no pose floats or sinks. The seat height of chairs and benches equals the hip height of
`SIT_CHAIR`, so sitting lands exactly (tested).

## Movements (all reusable, all functions of time)

| Movement | Implementation |
|----------|----------------|
| idle | breathing: torso, neck, arms; per-character phase offset from the entity id |
| walk, run | foot trajectories + two-bone IK (`animations/locomotion.py`); phase = distance / stride; hip height from an inverted-pendulum bob; arms follow the legs. Slow strolls take **shorter steps** (`step_scale` 0.45-1.25) so cadence stays natural |
| sit, stand | blend of the standing pose and `SIT_CHAIR` / `SIT_GROUND`, with a forward lean bump and feet planted (hip offset from FK); with `on`, the hips glide to the seat centre |
| look down / up | neck and head pitch plus the eyes; transient or held |
| point | near arm toward a stage position or entity, angle computed in body units |
| wave | near arm raised with an elbow oscillation |
| carry | both arms (or one) raised to hold an object; object centred on the hands |
| load (receive) | lean, neck droop, bent knees, shorter steps, plus a damped landing bounce |

Foot sliding is measured by `test_walk_feet_do_not_slide_while_planted` (median per-step slide of a
planted foot < 0.0005 body units for walk and run).

## Expressions

Numeric parameters that blend linearly (`expressions.py`): brow raise/tilt, eye openness, eye smile,
mouth curve/openness, plus a neck `droop` and torso `posture` offset. Seven faces: `neutral happy sad
worried surprised tired relieved`. `emotion` actions cross-fade between any two; the posture of a sad
or tired face also slumps the body.

## Attachment points

`back` (a pile that grows backward, stone `i` offset by the `PILE` table), `hands` (midpoint of both
hands), `hand_r`, `hand_l`, `head`, plus internal `feet`. Objects on the back draw **behind** the torso,
the others in front. Objects fly to a point (`receive`/`carry`) and fly from it to the floor
(`put_down`) with the matrix interpolated, tracking a moving anchor.

## Hand-drawn feel

`texture.boil` (px) wobbles joints deterministically per time bucket (8 Hz) and per character, like
redrawn ink lines. Both built-in styles use 0.5-0.6 px; set it to 0 for perfectly steady lines.

## Adding a rig

Create `characters/<rig>.py` with a state dataclass, `compose_pose`, `anchors` and `build_display`
(returning a `DisplayList`), register it in `contracts/character.py` (`type` literal) and in
`core/scene.py::_character`. Keep joints, ground solving and attachment anchors; reuse `Expression`.
