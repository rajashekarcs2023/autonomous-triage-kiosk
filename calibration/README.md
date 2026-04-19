# Calibration

Reference calibration files for the SO-101 follower and leader arms used
in this project. They are produced by `lerobot-calibrate` and are specific
to the physical arm that produced them — **do not use these on a different
arm**; run `scripts/calibrate_follower.sh` and `scripts/calibrate_leader.sh`
to generate your own.

## Files

- `so101_follower.json` — follower arm (the one that physically executes
  motions in front of the patient).
- `so101_leader.json` — leader teleoperator arm (used only during recording).

## Schema

Each file maps servo names to calibration parameters:

```json
{
  "shoulder_pan":   { "id": 1, "drive_mode": 0, "homing_offset": ..., "range_min": ..., "range_max": ... },
  "shoulder_lift":  { "id": 2, ... },
  "elbow_flex":     { "id": 3, ... },
  "wrist_flex":     { "id": 4, ... },
  "wrist_roll":     { "id": 5, ... },
  "gripper":        { "id": 6, ... }
}
```

- `homing_offset` — servo tick offset applied so 0 maps to the logical zero.
- `range_min` / `range_max` — raw servo ticks at the physical limits.
- `drive_mode` — 0 (normal) or 1 (reversed).

## Where LeRobot reads these from

When you run any LeRobot CLI with `--robot.id=my_awesome_follower_arm`, it
loads the calibration from:

```
~/.cache/huggingface/lerobot/calibration/robots/so101_follower/my_awesome_follower_arm.json
```

To use the versions in this repo, copy them into that path.
