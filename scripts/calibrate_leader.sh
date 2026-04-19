#!/usr/bin/env bash
# Calibrate the SO-101 leader teleoperator arm.

set -euo pipefail

lerobot-calibrate \
  --teleop.type=so101_leader \
  --teleop.port=/dev/tty.usbmodem5AE60552891 \
  --teleop.id=my_awesome_leader_arm
