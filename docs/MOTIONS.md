# Motion Library

All kiosk behaviors are macro teleop demonstrations recorded with LeRobot
and replayed via `lerobot-replay`. This document explains the recording
protocol and the meaning of each motion.

## Recording protocol

Every motion starts and ends at the same **home pose**: arm upright, gripper
open, facing the patient zone. This is critical — replayed trajectories
only look right if the arm starts from the same pose as during recording.

For each macro:

1. Place props in their marked positions on the kiosk surface.
2. Bring the arm to home pose.
3. Start `scripts/record_motion.sh` with an appropriate `EPISODE_TIME_S`.
4. Pilot the leader arm smoothly through the motion.
5. Return to home pose before the episode timer expires.
6. Verify the replay looks clean before committing to this episode index.

## Motion catalog

### `GREETING` — kiosk_motions ep 7
- **Goal**: welcome the patient.
- **Motion**: raised arm, 2–3 side-to-side waves, return to home.
- **Duration**: ~20 s
- **Notes**: runs in parallel with the "Hello, I am your intake assistant"
  speech, so it should feel more like a "notice me" gesture than a functional
  reach.

### `PRESENT_THERMOMETER` — kiosk_motions ep 4
- **Goal**: retrieve the thermometer (white box) and extend it toward
  the patient.
- **Motion**: reach → close gripper → lift → extend → pause → retract →
  release on tray → home.
- **Duration**: ~15 s

### `PRESENT_PULSE_OX` — pick_drop_right ep 37
- **Goal**: retrieve the pulse oximeter (black box) and extend it.
- **Motion**: identical pattern to thermometer but from a different
  pickup location.
- **Duration**: ~30 s (carried over from an earlier dataset; longer
  than strictly needed).

### `PRESENT_BP` — kiosk_motions ep 12
- **Goal**: retrieve the blood pressure cuff.
- **Motion**: reach → grip → lift → extend → return.
- **Duration**: ~20 s

### `HAND_RED_TOKEN` — kiosk_motions ep 8
- **Goal**: pick the red (critical) token and hand it to the patient.
- **Motion**: reach → grip → raise → extend outward → release → retract
  → home.
- **Duration**: ~15 s
- **Trigger**: `triage == CRITICAL`

### `HAND_YELLOW_TOKEN` — kiosk_motions ep 14
- **Goal**: same as red, for the yellow (urgent) token.
- **Trigger**: `triage == URGENT`

### `HAND_GREEN_TOKEN` — kiosk_motions ep 2
- **Goal**: same as red, for the green (non-urgent) token.
- **Trigger**: `triage == NON_URGENT`

## Re-recording a motion

Because LeRobot datasets append episodes rather than replace, re-recording
a motion creates a new index. Two options:

1. **Append + repoint**: record the new episode and update the index in
   `ACTION_CATALOG` in `arm_agent.py`. Old episode stays but is unused.
   This is what we did in practice — episode indices 8 (red) and 12 (BP)
   are both re-records.

2. **Delete + re-record**: use `scripts/delete_episode.sh` to remove the
   bad episode. Warning: this **reindexes** all higher episodes down by 1,
   so you must update every catalog entry above the deleted index.

Best practice during rapid iteration: append. Clean up at the end.
