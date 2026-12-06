#!/usr/bin/env bash
# Generate buildathon voiceover MP3s with edge-tts.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${ROOT}/.tools/showcase-venv/bin/python"
EDGE="${ROOT}/.tools/showcase-venv/bin/edge-tts"
OUT="${ROOT}/docs/showcase"
VOICE="${VOICE:-en-US-AndrewNeural}"

mkdir -p "${OUT}/audio"
"$EDGE" --voice "$VOICE" --file "${OUT}/script_full.txt" --write-media "${OUT}/vizent-buildathon-vo.mp3" --write-subtitles "${OUT}/audio/full.vtt"
"$EDGE" --voice "$VOICE" --file "${OUT}/script_elevator.txt" --write-media "${OUT}/vizent-elevator-vo.mp3" --write-subtitles "${OUT}/audio/elevator.vtt"

"$PY" - <<PY
from pathlib import Path
for p in ["vizent-buildathon-vo.mp3", "vizent-elevator-vo.mp3"]:
    f = Path("${OUT}") / p
    print(f"{p}: {f.stat().st_size} bytes")
PY
