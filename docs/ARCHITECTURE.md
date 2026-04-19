# Architecture

## Overview

The Autonomous Triage Kiosk is a two-agent, event-driven system built on top
of LeRobot. It splits responsibilities between a **perception + conversation**
agent and a **motion** agent, connected by a simple JSON-over-TCP protocol.

```
┌───────────────────────────────────────────────────────────────────────┐
│                           PATIENT (human)                              │
└───────────────────────────────────────────────────────────────────────┘
                  │                         ▲
        approach  │                         │  speech (macOS say)
                  ▼                         │
     ┌──────────────────┐         ┌─────────────────────┐
     │ Arduino Uno      │ serial  │  intake_agent.py    │
     │  + HC-SR04       │────────▶│                     │
     │  presence sensor │ 9600    │  - voice intake     │
     └──────────────────┘         │    (SpeechRecognition│
                                  │     + Google STT)    │
                                  │  - triage classifier │
                                  │  - action sequencer  │
                                  └──────────┬──────────┘
                                             │
                       JSON over TCP :8765   │  {"action":"PRESENT_BP",
                                             ▼   "payload":{...}}
                                  ┌─────────────────────┐
                                  │   arm_agent.py      │
                                  │                     │
                                  │  - ACTION_CATALOG   │
                                  │  - lerobot-replay   │
                                  │    subprocess per   │
                                  │    action           │
                                  └──────────┬──────────┘
                                             │ USB serial
                                             ▼
                                  ┌─────────────────────┐
                                  │  SO-101 Follower    │
                                  │  (6-DOF arm)        │
                                  └─────────────────────┘
```

## Why two agents?

1. **Separation of concerns** — the intake brain has nothing to do with
   low-level motor control, and the motion brain has nothing to do with
   voice or triage.
2. **Independent restarts** — if the arm crashes or needs recalibration,
   the intake agent keeps running; we just restart `arm_agent.py`.
3. **Future deployability** — the motion agent can move onto an embedded
   controller next to the arm, with the intake brain running in the cloud.

## Protocol

Every message is a single JSON line (`\n`-delimited), UTF-8:

### Request (intake → arm)
```json
{
  "action": "HAND_RED_TOKEN",
  "payload": {
    "reason": "chest pain",
    "symptoms": "can't breathe",
    "duration": "20 minutes",
    "triage": "CRITICAL"
  }
}
```

### Response (arm → intake)
```json
{
  "status": "completed",
  "action": "HAND_RED_TOKEN",
  "episode": 8,
  "dataset": "rajv24/kiosk_motions",
  "message": "replay completed"
}
```

## Concurrency model

- **GREETING** is fired asynchronously (Python thread) so the arm waves
  in parallel with the welcome speech.
- **Vitals** and **token handoff** run sequentially; each must complete
  before the next narration plays so audio lines up with motion.
- The arm agent has an internal `threading.Lock()` to guarantee that only
  one replay runs at a time even if multiple requests arrive.

## Action catalog

All actions are macro teleop demonstrations recorded once with
`lerobot-record` and replayed on demand with `lerobot-replay`.

| Action | Dataset | Episode |
|---|---|---|
| `GREETING` | `rajv24/kiosk_motions` | 7 |
| `PRESENT_PULSE_OX` | `rajv24/pick_drop_right` | 37 |
| `PRESENT_THERMOMETER` | `rajv24/kiosk_motions` | 4 |
| `PRESENT_BP` | `rajv24/kiosk_motions` | 12 |
| `HAND_RED_TOKEN` | `rajv24/kiosk_motions` | 8 |
| `HAND_YELLOW_TOKEN` | `rajv24/kiosk_motions` | 14 |
| `HAND_GREEN_TOKEN` | `rajv24/kiosk_motions` | 2 |

## Data format

Each recorded episode is stored in LeRobot's v3.0 dataset format:

- `data/chunk-XXX/file-YYY.parquet` — per-frame state + action vectors
  (shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll,
  gripper), 30 Hz.
- `videos/observation.images.top/…mp4` — top camera, 640×480 @ 30 fps,
  SVT-AV1 encoded.
- `videos/observation.images.side/…mp4` — side camera, same format.
- `meta/info.json` — schema + dataset metadata (see `dataset_info/`).

## Failure modes and fallbacks

- **Arduino disconnect**: intake agent logs the error and sleeps 1 s,
  then retries. It never dies.
- **Speech recognition unavailable**: the `listen()` function gracefully
  falls back to keyboard `input()`.
- **Unknown action**: arm agent returns `{"status":"error", ...}` without
  touching the hardware.
- **Replay timeout** (90 s default): subprocess is killed, error is
  logged, the agent stays up.
