#!/usr/bin/env bash
# Replay a specific episode from a LeRobot dataset on the physical follower arm.
#
# Usage:
#   ./scripts/replay_motion.sh <episode_index> [dataset_name]
#
# Example:
#   ./scripts/replay_motion.sh 7                # replay ep 7 from kiosk_motions (greeting)
#   ./scripts/replay_motion.sh 37 pick_drop_right   # replay ep 37 from pick_drop_right

set -euo pipefail

EPISODE="${1:?usage: $0 <episode_index> [dataset_name]}"
DATASET="${2:-kiosk_motions}"
HF_USER="${HF_USER:-rajv24}"

lerobot-replay \
  --robot.type=so101_follower \
  --robot.port=/dev/tty.usbmodem5AE60848871 \
  --robot.id=my_awesome_follower_arm \
  --dataset.repo_id="${HF_USER}/${DATASET}" \
  --dataset.episode="${EPISODE}" \
  --play_sounds=false
