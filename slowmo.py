#!/usr/bin/env python3
"""Slow-motion video tool.

Build a long slow-motion video from a short video clip and a full
audio track (for example, a full album).

The video is slowed down, looped until it is exactly as long as the
audio, and its original audio is replaced entirely by the audio file.
The output is 640x360, full 16:9, with no black bars and no cropping.
Vertical input is centred on a blurred copy of itself so it fills
the 16:9 frame.

Usage:
    python3 slowmo.py --video INPUT.mp4 --audio ALBUM.mp4 --output OUT.mp4

Requirements:
    Python 3.9 or later, and ffmpeg / ffprobe on PATH.
    No third-party Python packages are required.
"""

import argparse
import math
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_SPEED = 0.5
DEFAULT_WIDTH = 640
DEFAULT_HEIGHT = 360
DEFAULT_FPS = 25
DEFAULT_CRF = 23
DEFAULT_PRESET = "medium"
DEFAULT_AUDIO_BITRATE = "192k"
# Warn above this size; the tool does not hard-fail on large output,
# because the final size depends on the source material.
SIZE_WARNING_MB = 500
# Acceptable difference between the output duration and the audio
# duration when verifying the result, in seconds.
DURATION_TOLERANCE = 0.5


def fail(message: str) -> None:
    """Print an error to stderr and exit with a non-zero status."""
    print(f"Error: {message}", file=sys.stderr, flush=True)
    sys.exit(1)


def check_dependencies() -> None:
    """Check that ffmpeg and ffprobe are available.

    Exits with a clear message if either one is missing, instead of
    failing later with a confusing subprocess error.
    """
    missing = [name for name in ("ffmpeg", "ffprobe") if shutil.which(name) is None]
    if missing:
        fail(
            "ffmpeg is required but not found: "
            + ", ".join(missing)
            + " is missing from PATH. Install FFmpeg, then try again. "
            "See https://ffmpeg.org/download.html"
        )


def probe_duration(path: Path) -> float:
    """Return the duration of a media file in seconds, using ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        fail(f"Could not read duration of {path}: {result.stderr.strip()}")
    try:
        return float(result.stdout.strip())
    except ValueError:
        fail(f"Could not parse duration of {path}: {result.stdout.strip()!r}")
    return 0.0  # Unreachable, kept for type checkers.


def probe_video(path: Path) -> dict:
    """Return width, height and duration of the output file."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        fail(f"Could not verify output {path}: {result.stderr.strip()}")
    values = {}
    for line in result.stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


def has_audio_stream(path: Path) -> bool:
    """Return True if the file has at least one audio stream."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-select_streams", "a",
            "-show_entries", "stream=index",
            "-of", "csv=p=0",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0 and bool(result.stdout.strip())


def build_video_filter(width: int, height: int, speed: float, fps: int) -> str:
    """Build the video filter graph.

    The slowed video is split into two copies. One copy is scaled up
    to fill the frame and blurred to become the background. The other
    copy is scaled to fit inside the frame without cropping and is
    centred on top of it. This fills 16:9 for both landscape and
    vertical input, with no black bars.

    setpts slows the video down: at speed 0.5 each frame lasts twice
    as long, so the clip runs at half speed.
    """
    return (
        f"[0:v]setpts=PTS/{speed},"
        f"split=2[bg][fg];"
        f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},gblur=sigma=20[bg];"
        f"[fg]scale={width}:{height}:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2,"
        f"setsar=1,format=yuv420p,fps={fps}[v]"
    )


def run_ffmpeg(command: list) -> None:
    """Run ffmpeg, showing its progress output, and fail on error."""
    print("Rendering with FFmpeg...")
    result = subprocess.run(command, check=False)
    if result.returncode != 0:
        fail(
            "FFmpeg failed. Re-run with the same arguments to see the "
            "full FFmpeg output, or check that the input files are valid."
        )


def main() -> None:
    # Flush status lines immediately, so they appear before FFmpeg's
    # progress output even when stdout is piped.
    sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(
        description=(
            "Make a slow-motion video from a video clip and an audio track. "
            "The video is slowed down and looped to match the audio length, "
            "and its original audio is replaced entirely by the audio file."
        )
    )
    parser.add_argument("--video", required=True, help="Input video file")
    parser.add_argument("--audio", required=True, help="Input audio file (for example, a full album)")
    parser.add_argument("--output", required=True, help="Output video file, for example out.mp4")
    parser.add_argument(
        "--speed",
        type=float,
        default=DEFAULT_SPEED,
        help=f"Playback speed for the video, default {DEFAULT_SPEED} (half speed). Must be between 0.1 and 1.0.",
    )
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH, help=f"Output width in pixels, default {DEFAULT_WIDTH}")
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT, help=f"Output height in pixels, default {DEFAULT_HEIGHT}")
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS, help=f"Output frame rate, default {DEFAULT_FPS}")
    parser.add_argument("--crf", type=int, default=DEFAULT_CRF, help=f"H.264 quality (lower is better), default {DEFAULT_CRF}")
    parser.add_argument("--preset", default=DEFAULT_PRESET, help=f"x264 preset, default {DEFAULT_PRESET}")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite the output file if it already exists")
    args = parser.parse_args()

    check_dependencies()

    if not 0.1 <= args.speed <= 1.0:
        fail("--speed must be between 0.1 and 1.0")
    if args.width <= 0 or args.height <= 0:
        fail("--width and --height must be positive")
    if args.fps <= 0:
        fail("--fps must be positive")

    video_path = Path(args.video)
    audio_path = Path(args.audio)
    output_path = Path(args.output)

    if not video_path.is_file():
        fail(f"Video file not found: {video_path}")
    if not audio_path.is_file():
        fail(f"Audio file not found: {audio_path}")
    if not has_audio_stream(audio_path):
        fail(f"No audio stream found in: {audio_path}")
    if output_path.exists() and not args.overwrite:
        fail(f"Output already exists: {output_path} (use --overwrite to replace it)")
    if output_path.parent != Path(".") and output_path.parent != Path(""):
        output_path.parent.mkdir(parents=True, exist_ok=True)

    video_duration = probe_duration(video_path)
    audio_duration = probe_duration(audio_path)
    if video_duration <= 0:
        fail(f"Video duration is zero or unreadable: {video_path}")
    if audio_duration <= 0:
        fail(f"Audio duration is zero or unreadable: {audio_path}")

    slowed_duration = video_duration / args.speed
    loops = max(1, math.ceil(audio_duration / slowed_duration))
    print(f"Video: {video_path} ({video_duration:.2f}s)")
    print(f"Audio: {audio_path} ({audio_duration:.2f}s)")
    print(f"Speed: {args.speed}x, slowed video: {slowed_duration:.2f}s, loops: {loops}")
    print(f"Output: {output_path} ({args.width}x{args.height}, {args.fps} fps)")

    video_filter = build_video_filter(args.width, args.height, args.speed, args.fps)

    # -stream_loop repeats the video input before it is slowed down,
    # so the slowed clip repeats enough times to cover the audio.
    # -t trims the result to exactly the audio duration. The video
    # stream comes from input 0, the audio stream from input 1 only;
    # the original audio of the video is never used.
    command = [
        "ffmpeg",
        "-y" if args.overwrite else "-n",
        "-stream_loop", str(loops - 1),
        "-i", str(video_path),
        "-i", str(audio_path),
        "-filter_complex", video_filter,
        "-map", "[v]",
        "-map", "1:a:0",
        "-t", f"{audio_duration:.3f}",
        "-c:v", "libx264",
        "-preset", args.preset,
        "-crf", str(args.crf),
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", DEFAULT_AUDIO_BITRATE,
        "-movflags", "+faststart",
        str(output_path),
    ]
    run_ffmpeg(command)

    # Verify the result.
    info = probe_video(output_path)
    out_duration = float(info.get("duration", 0))
    out_width = int(info.get("width", 0))
    out_height = int(info.get("height", 0))
    size_mb = output_path.stat().st_size / (1024 * 1024)

    print(f"Done: {output_path}")
    print(f"Duration: {out_duration:.2f}s (audio: {audio_duration:.2f}s)")
    print(f"Resolution: {out_width}x{out_height}")
    print(f"Size: {size_mb:.1f} MB")

    problems = []
    if abs(out_duration - audio_duration) > DURATION_TOLERANCE:
        problems.append(
            f"duration differs from the audio by more than {DURATION_TOLERANCE}s"
        )
    if out_width != args.width or out_height != args.height:
        problems.append(f"resolution is {out_width}x{out_height}, expected {args.width}x{args.height}")
    if problems:
        fail("Verification failed: " + "; ".join(problems))
    if size_mb > SIZE_WARNING_MB:
        print(f"Warning: output is over {SIZE_WARNING_MB} MB. "
              "Consider a higher --crf value or a shorter audio track.")
    print("Verification passed.")


if __name__ == "__main__":
    main()
