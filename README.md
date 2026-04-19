# Autonomous Triage Kiosk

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

## Files

- `intake_agent.py` — voice intake + Arduino presence + triage classifier + action orchestration
- `arm_agent.py` — TCP server that maps action names to `lerobot-replay` subprocess calls
- `read_arduino.py` — standalone Arduino serial monitor (debugging)
- `doc.md` — long-form project writeup (inspiration, challenges, what's next)

## Next steps

- Replace keyword triage with an LLM (GPT-4 / medical fine-tune)
- Integrate real Bluetooth vitals instruments (actually read SpO2, temp, BP)
- Add computer vision for visible distress signals
- Multi-language voice support
- Electronic handoff to nursing-station dashboard
- Learned visuomotor policies (ACT / Diffusion Policy) to replace macro replay

## License

MIT
