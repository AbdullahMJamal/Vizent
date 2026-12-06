#!/usr/bin/env bash
# Assemble 16:9 walkthrough + elevator MP4s from demo frames + TTS VO.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${ROOT}/.tools/showcase-venv/bin/python"
OUT="${ROOT}/docs/showcase"
SEQ="${OUT}/frames/seq"
"$PY" - <<'PY'
from __future__ import annotations

import math
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg

ROOT = Path("/mnt/c/Users/Abdul/Desktop/Vizent")
OUT = ROOT / "docs/showcase"
SEQ = OUT / "frames/seq"
FF = imageio_ffmpeg.get_ffmpeg_exe()
W, H = 1920, 1080


def duration(path: Path) -> float:
    r = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", r.stderr)
    if not m:
        raise RuntimeError(f"no duration for {path}\n{r.stderr[-400:]}")
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def assemble(frames: list[Path], audio: Path, out: Path, title: str) -> None:
    aud_dur = duration(audio)
    n = len(frames)
    if n == 0:
        raise SystemExit("no frames")
    # slight overshoot so last frame covers audio end
    per = max(1.5, (aud_dur + 0.4) / n)
    work = OUT / "audio" / f"_work_{out.stem}"
    work.mkdir(parents=True, exist_ok=True)
    scaled: list[Path] = []
    for i, src in enumerate(frames, 1):
        dst = work / f"f{i:02d}.png"
        # pad to 16:9 letterbox on brand navy
        subprocess.run(
            [
                FF,
                "-y",
                "-i",
                str(src),
                "-vf",
                f"scale={W}:{H}:force_original_aspect_ratio=decrease,"
                f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:#0B1F3A,"
                "format=yuv420p",
                str(dst),
            ],
            check=True,
            capture_output=True,
        )
        scaled.append(dst)

    concat = work / "concat.txt"
    lines = []
    for p in scaled:
        lines.append(f"file '{p.as_posix()}'")
        lines.append(f"duration {per:.3f}")
    # ffmpeg concat demuxer needs last file repeated
    lines.append(f"file '{scaled[-1].as_posix()}'")
    concat.write_text("\n".join(lines) + "\n", encoding="utf-8")

    silent = work / "video_noaudio.mp4"
    subprocess.run(
        [
            FF,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat),
            "-vf",
            f"fps=30,format=yuv420p",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(silent),
        ],
        check=True,
        capture_output=True,
    )

    # soft fade in/out on audio + mux; trim/pad video to audio length
    subprocess.run(
        [
            FF,
            "-y",
            "-i",
            str(silent),
            "-i",
            str(audio),
            "-filter_complex",
            f"[1:a]afade=t=in:st=0:d=0.4,afade=t=out:st={max(0.1, aud_dur - 0.6):.2f}:d=0.5[a]",
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-metadata",
            f"title={title}",
            "-metadata",
            "artist=VIZENT",
            str(out),
        ],
        check=True,
        capture_output=True,
    )
    print(f"Wrote {out} ({duration(out):.1f}s) from {n} frames @ ~{per:.1f}s each")


def burn_captions(video: Path, ass: Path) -> None:
    """Footer bar + centered ASS captions pinned to the bottom."""
    if not ass.exists():
        print(f"skip captions (missing {ass.name})")
        return
    tmp = video.with_name(video.stem + "-captioned.mp4")
    ass_esc = str(ass.resolve()).replace("\\", "/").replace(":", "\\:")
    # Full-bleed UI + solid navy footer bar; ASS captions centered in that bar
    vf = (
        f"drawbox=x=0:y=ih-100:w=iw:h=100:color=0x0B1F3A:t=fill,"
        f"ass={ass_esc}"
    )
    r = subprocess.run(
        [
            FF,
            "-y",
            "-i",
            str(video),
            "-vf",
            vf,
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(tmp),
        ],
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-800:])
    tmp.replace(video)
    print(f"Burned footer captions → {video.name}")


all_frames = sorted(SEQ.glob("*.png"))
assemble(
    all_frames,
    OUT / "vizent-buildathon-vo.mp3",
    OUT / "vizent-buildathon-walkthrough.mp4",
    "VIZENT Buildathon Walkthrough",
)
burn_captions(OUT / "vizent-buildathon-walkthrough.mp4", OUT / "audio" / "full.ass")

# Elevator: open + how + receiving + ledger + assistant
elev_idx = [0, 2, 7, 9, 10]  # 01,03,08,10,11 (0-based)
elev_frames = [all_frames[i] for i in elev_idx if i < len(all_frames)]
assemble(
    elev_frames,
    OUT / "vizent-elevator-vo.mp3",
    OUT / "vizent-elevator.mp4",
    "VIZENT Elevator Pitch",
)
burn_captions(OUT / "vizent-elevator.mp4", OUT / "audio" / "elevator.ass")
PY
