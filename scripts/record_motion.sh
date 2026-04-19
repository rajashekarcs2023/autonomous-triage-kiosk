#!/usr/bin/env bash
# Record a single teleop episode and append it to the kiosk_motions dataset
# on the Hugging Face Hub.
#
# Usage:
#   HF_USER=rajv24 TASK="Hand a red token to the patient" ./scripts/record_motion.sh
#
# Optional env vars:
#   EPISODE_TIME_S (default 15)
#   RESET_TIME_S   (default 10)
#   DATASET        (default kiosk_motions)

set -euo pipefail

: "${HF_USER:?set HF_USER=<your-hf-username>}"
: "${TASK:?set TASK=\"<short task description>\"}"

EPISODE_TIME_S="${EPISODE_TIME_S:-15}"
RESET_TIME_S="${RESET_TIME_S:-10}"
DATASET="${DATASET:-kiosk_motions}"

lerobot-record \
  --robot.type=so101_follower \
  --robot.port=/dev/tty.usbmodem5AE60848871 \
  --robot.id=my_awesome_follower_arm \
  --robot.cameras="{ top: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}, side: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}" \
  --teleop.type=so101_leader \
  --teleop.port=/dev/tty.usbmodem5AE60552891 \
  --teleop.id=my_awesome_leader_arm \
  --display_data=true \
  --dataset.repo_id="${HF_USER}/${DATASET}" \
  --dataset.num_episodes=1 \
  --dataset.episode_time_s="${EPISODE_TIME_S}" \
  --dataset.reset_time_s="${RESET_TIME_S}" \
  --dataset.single_task="${TASK}" \
  --resume=true
