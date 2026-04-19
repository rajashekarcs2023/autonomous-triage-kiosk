# Setup Guide

This walks you from an unboxed SO-101 kit to a working kiosk pipeline.

## 1. Install LeRobot

Follow the [LeRobot installation guide](https://github.com/huggingface/lerobot)
to clone the repo, create a conda environment, and install the package.

```bash
conda create -n lerobot python=3.12 -y
conda activate lerobot
cd ~ && git clone https://github.com/huggingface/lerobot.git
cd lerobot && pip install -e ".[feetech]"
```

## 2. Clone this repo

```bash
cd ~
git clone https://github.com/rajashekarcs2023/autonomous-triage-kiosk.git
cd autonomous-triage-kiosk
```

## 3. Install kiosk dependencies

```bash
brew install portaudio                        # for pyaudio
pip install -r requirements.txt
```

## 4. Hugging Face login

```bash
huggingface-cli login
export HF_USER=<your-hf-username>
```

## 5. Identify serial ports

Plug in the follower arm, leader arm, and Arduino one at a time and
check which USB device appears each time:

```bash
ls /dev/tty.usbmodem*
```

Update the port constants in `arm_agent.py` and `intake_agent.py` to
match your setup.

## 6. Calibrate the arms

Each arm must be calibrated once:

```bash
./scripts/calibrate_follower.sh
./scripts/calibrate_leader.sh
```

The calibration files are written to
`~/.cache/huggingface/lerobot/calibration/`. We've included our
reference calibrations in `calibration/` for comparison.

## 7. Flash the Arduino

Open `arduino/presence_sensor.ino` in the Arduino IDE, select the
right board, and upload. The serial monitor should emit `READY`
and then `PERSON_NEAR` / `PERSON_GONE` events as you approach /
step away from the sensor.

## 8. Record the kiosk motions

Each macro is a single teleop demonstration. Record them one at a time:

```bash
HF_USER=rajv24 TASK="Wave hello to the patient" EPISODE_TIME_S=20 \
  ./scripts/record_motion.sh
# ... repeat for each motion
```

Note the episode index printed by each recording and update the
`ACTION_CATALOG` in `arm_agent.py` accordingly.

## 9. Verify each motion replays

```bash
./scripts/replay_motion.sh 7    # greeting
./scripts/replay_motion.sh 4    # thermometer
./scripts/replay_motion.sh 12   # BP
# etc.
```

## 10. Run the full pipeline

```bash
# Terminal 1
python arm_agent.py

# Terminal 2
python intake_agent.py
```

Or use the all-in-one launcher:

```bash
./scripts/run_kiosk.sh
```

Walk into the ultrasonic sensor range and watch the kiosk come alive.
