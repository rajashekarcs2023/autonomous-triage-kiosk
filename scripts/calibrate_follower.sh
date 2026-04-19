#!/usr/bin/env bash
# Calibrate the SO-101 follower arm.
# Run this once after assembling / rewiring the arm.
# It will walk you through moving each joint through its full range of motion.

set -euo pipefail

lerobot-calibrate \
  --robot.type=so101_follower \
  --robot.port=/dev/tty.usbmodem5AE60848871 \
  --robot.id=my_awesome_follower_arm
