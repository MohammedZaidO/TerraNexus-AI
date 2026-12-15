#!/usr/bin/env python3
"""
Append your physical Arduino Uno (COM6) bench recording to the TerraNexus AI 1080p demo video.

Usage:
  python scripts/video/append_physical_footage.py --clip path/to/my_com6_recording.mp4
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BASE = REPO_ROOT / "docs" / "video" / "TerraNexus_AI_Milestone3_Demo_1080p.mp4"
DEFAULT_OUT = REPO_ROOT / "docs" / "video" / "TerraNexus_AI_Milestone3_Demo_With_Physical_Proof_1080p.mp4"


def main() -> None:
    parser = argparse.ArgumentParser(description="Append physical Arduino Uno COM6 clip to TerraNexus AI 1080p demo.")
    parser.add_argument("--clip", required=True, help="Path to your physical Arduino Uno video/screen recording (.mp4/.mov/.mkv)")
    parser.add_argument("--base", default=str(DEFAULT_BASE), help="Base TerraNexus 1080p demo MP4")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="Output merged 1080p MP4 path")
    args = parser.parse_args()

    clip_path = Path(args.clip).resolve()
    base_path = Path(args.base).resolve()
    out_path = Path(args.out).resolve()
    norm_clip = out_path.with_suffix(".physical_norm.mp4")

    # Normalize physical clip to 1920x1080 @ 30fps H.264 + 48kHz AAC (letterboxed cleanly if aspect differs)
    subprocess.check_call(
        [
            "ffmpeg", "-y", "-i", str(clip_path),
            "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=#0B1F17,fps=30,format=yuv420p",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            str(norm_clip),
        ]
    )

    concat_list = out_path.with_suffix(".concat.txt")
    concat_list.write_text(f"file '{base_path}'\nfile '{norm_clip}'\n", encoding="utf-8")
    subprocess.check_call(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-c", "copy", "-movflags", "+faststart",
            str(out_path),
        ]
    )
    norm_clip.unlink(missing_ok=True)
    concat_list.unlink(missing_ok=True)
    print(f"Merged final video with physical COM6 proof -> {out_path}")


if __name__ == "__main__":
    main()
