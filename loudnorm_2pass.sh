#!/usr/bin/env bash
# loudnorm_2pass.sh — two-pass loudness mastering with ffmpeg loudnorm.
#
# Why two passes: single-pass loudnorm normalizes dynamically and can
# pump audibly on dialogue-heavy material. Measuring first and then
# applying a *linear* correction keeps dynamics intact while hitting
# the target integrated loudness and true-peak ceiling.
#
# Usage:
#   ./loudnorm_2pass.sh INPUT OUTPUT [TARGET_I] [TARGET_TP]
#
#   INPUT     media file with an audio stream
#   OUTPUT    destination file (video stream is copied, audio re-encoded)
#   TARGET_I  integrated loudness in LUFS   (default: -16)
#   TARGET_TP true-peak ceiling in dBTP     (default: -1.5)
#
# Example (streaming delivery):
#   ./loudnorm_2pass.sh film.mp4 film-mastered.mp4 -16 -1.5
#
# Requires: ffmpeg, python3 (JSON parsing of the measurement).

set -euo pipefail

INPUT="${1:?usage: loudnorm_2pass.sh INPUT OUTPUT [TARGET_I] [TARGET_TP]}"
OUTPUT="${2:?usage: loudnorm_2pass.sh INPUT OUTPUT [TARGET_I] [TARGET_TP]}"
TARGET_I="${3:--16}"
TARGET_TP="${4:--1.5}"
LRA=11

echo "Pass 1/2: measuring loudness of $INPUT ..."
MEASURE_JSON="$(
  ffmpeg -hide_banner -i "$INPUT" -vn \
    -af "loudnorm=I=${TARGET_I}:TP=${TARGET_TP}:LRA=${LRA}:print_format=json" \
    -f null - 2>&1 | sed -n '/^{$/,/^}$/p'
)"

if [ -z "$MEASURE_JSON" ]; then
  echo "error: loudnorm measurement produced no JSON" >&2
  exit 1
fi

# Extract measured_* values and the suggested offset.
read -r M_I M_TP M_LRA M_THRESH M_OFFSET <<EOF
$(printf '%s' "$MEASURE_JSON" | python3 -c '
import json, sys
d = json.load(sys.stdin)
print(d["input_i"], d["input_tp"], d["input_lra"], d["input_thresh"], d["target_offset"])
')
EOF

echo "  measured: I=${M_I} LUFS  TP=${M_TP} dBTP  LRA=${M_LRA}  thresh=${M_THRESH}  offset=${M_OFFSET}"
echo "Pass 2/2: applying linear normalization -> $OUTPUT ..."

ffmpeg -y -v error -i "$INPUT" -c:v copy \
  -af "loudnorm=I=${TARGET_I}:TP=${TARGET_TP}:LRA=${LRA}:measured_I=${M_I}:measured_TP=${M_TP}:measured_LRA=${M_LRA}:measured_thresh=${M_THRESH}:offset=${M_OFFSET}:linear=true" \
  -c:a aac -b:a 192k "$OUTPUT"

echo "Verifying ..."
ffmpeg -hide_banner -i "$OUTPUT" -vn -af "loudnorm=print_format=json" -f null - 2>&1 \
  | sed -n '/^{$/,/^}$/p' | grep -E '"input_i"|"input_tp"'

echo "Done: $OUTPUT"
