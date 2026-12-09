#!/usr/bin/env python3
"""Extract QC frames from a finished encode at given timestamps.

Frame-based QC rule of thumb: verify compliance items (subtitles,
overlays, logos, watermarks, episode cards) on frames sampled from the
*final encode*, never from the build log. Sample every shot switch and
every episode boundary, plus a few mid-shot frames.

Usage:
    python3 frame_qc.py VIDEO --times 1 4 8 15 22 30
    python3 frame_qc.py VIDEO --times 89 95 133 --outdir qc_frames

Output files are named f-<seconds>.jpg inside --outdir (default:
<video-stem>_qc). Requires ffmpeg on PATH.
"""

import argparse
import os
import subprocess
import sys


def extract_frame(video: str, seconds: float, out_path: str) -> bool:
    """Extract one frame at `seconds` into out_path. Returns success."""
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-ss", str(seconds), "-i", video,
        "-frames:v", "1", "-q:v", "3", out_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  ! t={seconds}s failed: {result.stderr.strip()[:200]}")
        return False
    return os.path.exists(out_path) and os.path.getsize(out_path) > 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", help="video file to sample")
    parser.add_argument(
        "--times", nargs="+", type=float, required=True,
        help="timestamps in seconds, e.g. --times 1 4 8 15",
    )
    parser.add_argument(
        "--outdir", default=None,
        help="output directory (default: <video-stem>_qc)",
    )
    args = parser.parse_args(argv)

    if not os.path.isfile(args.video):
        print(f"error: no such file: {args.video}", file=sys.stderr)
        return 1

    stem = os.path.splitext(os.path.basename(args.video))[0]
    outdir = args.outdir or f"{stem}_qc"
    os.makedirs(outdir, exist_ok=True)

    ok = 0
    for t in args.times:
        label = f"{t:g}".replace(".", "_")
        out_path = os.path.join(outdir, f"f-{label}.jpg")
        if extract_frame(args.video, t, out_path):
            print(f"  t={t:g}s -> {out_path}")
            ok += 1

    print(f"{ok}/{len(args.times)} frames written to {outdir}/")
    return 0 if ok == len(args.times) else 1


if __name__ == "__main__":
    raise SystemExit(main())
