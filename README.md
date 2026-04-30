# Autonomous Triage Kiosk

Demo Video : https://www.youtube.com/shorts/d_XY5jJ6XBA

> A robot arm that triages ER patients in under a minute. Takes your vitals, hands you a priority token. Zero wait.

An autonomous medical intake kiosk built on the [LeRobot](https://github.com/huggingface/lerobot) SO-101 arm, an Arduino ultrasonic sensor, and a voice-driven intake loop. When a patient approaches, the arm waves hello, asks their symptoms, presents the relevant vitals instruments (pulse oximeter / thermometer / BP cuff), classifies their case, and hands them a red / yellow / green priority token — all before a human provider is involved.

![architecture](https://img.shields.io/badge/Arm-SO--101-blue) ![arduino](https://img.shields.io/badge/Sensor-Arduino-green) ![lerobot](https://img.shields.io/badge/Framework-LeRobot-orange) ![voice](https://img.shields.io/badge/Voice-SpeechRecognition-purple)

## Architecture

```
┌──────────────────┐    serial    ┌──────────────────┐    TCP:8765    ┌──────────────────┐
│  Arduino +       │─────────────▶│  intake_agent.py │───────────────▶│  arm_agent.py    │
│  Ultrasonic HC-  │ PERSON_NEAR  │                  │  JSON actions  │                  │
│  SR04            │              │  - voice intake  │                │  - lerobot-replay│
└──────────────────┘              │  - triage logic  │                │  - SO-101 arm    │
                                  └──────────────────┘                └──────────────────┘
                                       │       ▲
                                       ▼       │
                                   macOS say / SpeechRecognition
```
<img width="385" height="225" alt="Screenshot 2026-04-30 at 3 56 38 PM" src="https://github.com/user-attachments/assets/36aafb8b-c9cc-4d3d-b139-664932c397e7" />

## Action catalog

The arm agent maps actions → teleop replays recorded with LeRobot:

| Action | Dataset | Episode |
|---|---|---|
| `GREETING` | `rajv24/kiosk_motions` | 7 |
| `PRESENT_PULSE_OX` | `rajv24/pick_drop_right` | 37 |
| `PRESENT_THERMOMETER` | `rajv24/kiosk_motions` | 4 |
| `PRESENT_BP` | `rajv24/kiosk_motions` | 12 |
| `HAND_RED_TOKEN` | `rajv24/kiosk_motions` | 8 |
| `HAND_YELLOW_TOKEN` | `rajv24/kiosk_motions` | 14 |
| `HAND_GREEN_TOKEN` | `rajv24/kiosk_motions` | 2 |

## Hardware

- **SO-101 follower + leader arm pair** (teleop'd once to record, then replayed autonomously)
- **Arduino Uno + HC-SR04 ultrasonic sensor** on `/dev/tty.usbmodem…` emitting `PERSON_NEAR` / `PERSON_GONE`
- **2× USB cameras** (top + side) for recording demonstrations
- **Colored tokens + medical props** (pulse oximeter / thermometer / BP cuff, on taped positions)

## Setup

Requires macOS with Python 3.12, [LeRobot](https://github.com/huggingface/lerobot) installed, and the SO-101 arm calibrated.

```bash
# 1. Install system deps (macOS)
brew install portaudio

# 2. Install Python deps
pip install -r requirements.txt

# 3. Make sure your LeRobot env is active and the SO-101 arm is calibrated
#    (follow the LeRobot getting-started guide).
```

## Running the pipeline

Open three terminals.

**Terminal 1 — arm agent:**
```bash
python arm_agent.py
```

**Terminal 2 — intake agent:**
```bash
python intake_agent.py
```

**Terminal 3 — (optional) raw Arduino monitor:**
```bash
python read_arduino.py
```

Walk into the ultrasonic sensor range → the arm waves, the kiosk speaks, and the full triage flow runs hands-free.

## Triage logic

A keyword-based classifier categorizes each patient:

| Example input | Triage | Vitals presented | Token |
|---|---|---|---|
| "chest pain, can't breathe" | `CRITICAL` | pulse ox | 🔴 red |
| "fever and cough 3 days" | `URGENT` | thermometer + pulse ox | 🟡 yellow |
| "mild headache" | `NON_URGENT` | BP cuff | 🟢 green |

Keyword lists live in `intake_agent.py` — easily swappable for an LLM classifier.

## Repository layout

```
autonomous-triage-kiosk/
├── intake_agent.py          # voice intake, Arduino listener, triage classifier
├── arm_agent.py             # TCP server — maps action names to lerobot-replay
├── read_arduino.py          # debugging helper for the HC-SR04 sensor
├── doc.md                   # long-form project writeup
├── requirements.txt
├── arduino/
│   └── presence_sensor.ino  # HC-SR04 firmware with hysteresis + edge events
├── calibration/
│   ├── so101_follower.json  # reference calibration (joint ids, offsets, limits)
│   └── so101_leader.json
├── dataset_info/
│   ├── kiosk_motions_info.json   # LeRobot v3.0 schema snapshot
│   ├── kiosk_motions_stats.json  # per-feature statistics
│   └── pick_drop_right_info.json
├── scripts/
│   ├── calibrate_follower.sh     # one-time arm calibration
│   ├── calibrate_leader.sh
│   ├── teleop_free.sh            # live teleop with camera preview
│   ├── record_motion.sh          # append a new teleop demonstration
│   ├── replay_motion.sh          # replay any episode on the physical arm
│   ├── delete_episode.sh         # prune bad episodes from a dataset
│   └── run_kiosk.sh              # launch arm_agent + intake_agent together
└── docs/
    ├── ARCHITECTURE.md           # two-agent design, protocol, failure modes
    ├── SETUP.md                  # zero-to-running walkthrough
    ├── MOTIONS.md                # motion library, recording protocol
    └── TRIAGE.md                 # classifier tiers, keywords, LLM migration path
```

## Datasets

All kiosk motions are hosted on the Hugging Face Hub:

- [`rajv24/kiosk_motions`](https://huggingface.co/datasets/rajv24/kiosk_motions)
- [`rajv24/pick_drop_right`](https://huggingface.co/datasets/rajv24/pick_drop_right)

Each episode is a 30-fps recording of the SO-101 follower arm executing a
single macro motion, with synchronized top + side camera views.

## Our robot setup

<p align="center">
  <img src="images/1.jpeg" alt="Kiosk hardware setup — SO-101 arm, tokens, and vitals instruments" width="90%"/>
</p>

<p align="center">
  <img src="images/2.jpeg" alt="SO-101 follower arm picking up a triage token" width="45%"/>
  <img src="images/3.jpeg" alt="Arm presenting a vitals instrument to the patient" width="45%"/>
</p>

## Next steps

- Replace keyword triage with an LLM (GPT-4 / medical fine-tune)
- Integrate real Bluetooth vitals instruments (actually read SpO2, temp, BP)
- Add computer vision for visible distress signals
- Multi-language voice support
- Electronic handoff to nursing-station dashboard
- Learned visuomotor policies (ACT / Diffusion Policy) to replace macro replay

## License

MIT
