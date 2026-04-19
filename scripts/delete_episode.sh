#!/usr/bin/env bash
# Delete one or more episodes from a LeRobot dataset on the Hugging Face Hub.
# Note: deleting an episode reindexes the remaining ones — plan your catalog
# updates accordingly.
#
# Usage:
#   ./scripts/delete_episode.sh <episode_index> [episode_index ...]
#
# Example:
#   ./scripts/delete_episode.sh 8
#   ./scripts/delete_episode.sh 3 5 9

set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "usage: $0 <episode_index> [episode_index ...]"
  exit 1
fi

HF_USER="${HF_USER:-rajv24}"
DATASET="${DATASET:-kiosk_motions}"

# Build a JSON array from the positional args
INDICES="["
for i in "$@"; do
  INDICES+="$i,"
done
INDICES="${INDICES%,}]"

python -m lerobot.scripts.lerobot_edit_dataset \
  --repo_id "${HF_USER}/${DATASET}" \
  --operation.type delete_episodes \
  --operation.episode_indices "${INDICES}"
