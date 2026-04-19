# Dataset Info

Metadata snapshots from the two Hugging Face LeRobot datasets that back
the kiosk's motion library. These are committed for reproducibility —
they document the exact schema, FPS, camera config, and feature shapes
that were used to record each episode.

## Files

- `kiosk_motions_info.json` — schema + stats for
  [`rajv24/kiosk_motions`](https://huggingface.co/datasets/rajv24/kiosk_motions).
  Holds the greeting, vitals (thermometer, BP), and token handoff episodes.

- `kiosk_motions_stats.json` — aggregated per-feature statistics
  (min/max/mean/std) across all episodes. Useful for normalization if you
  ever train a policy on this data.

- `pick_drop_right_info.json` — schema for
  [`rajv24/pick_drop_right`](https://huggingface.co/datasets/rajv24/pick_drop_right).
  Holds the pulse oximeter presentation episode (index 37).

## Key fields

From `info.json`:

| Field | Value |
|---|---|
| `codebase_version` | `v3.0` |
| `robot_type` | `so101_follower` |
| `fps` | 30 |
| `features.action.shape` | `[6]` (6-DOF joint positions) |
| `features.observation.state.shape` | `[6]` |
| `features.observation.images.top.shape` | `[480, 640, 3]` |
| `features.observation.images.side.shape` | `[480, 640, 3]` |

## Loading programmatically

```python
from lerobot.datasets.lerobot_dataset import LeRobotDataset

ds = LeRobotDataset("rajv24/kiosk_motions", episodes=[7])  # greeting
for sample in ds:
    print(sample["action"])            # shape (6,)
    print(sample["observation.state"]) # shape (6,)
```
