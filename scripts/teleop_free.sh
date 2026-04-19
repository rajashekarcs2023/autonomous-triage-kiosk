#!/usr/bin/env bash
# Free teleoperation — drive the follower arm from the leader arm with live
# camera preview. Useful for practicing a motion before recording it.

set -euo pipefail

lerobot-teleoperate \
  --robot.type=so101_follower \
  --robot.port=/dev/tty.usbmodem5AE60848871 \
  --robot.id=my_awesome_follower_arm \
  --robot.cameras="{ top: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}, side: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}" \
  --teleop.type=so101_leader \
  --teleop.port=/dev/tty.usbmodem5AE60552891 \
  --teleop.id=my_awesome_leader_arm \
  --display_data=true
