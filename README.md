# slowmo-video-tool

A command-line tool that turns a short video clip and a full audio track into a long slow-motion video.

The video is slowed down, looped until it is exactly as long as the audio, and its original audio is replaced entirely by the audio file. The output is 640x360, full 16:9, with no black bars and no cropping.

## What it does

- Slows the video to 0.5x by default (configurable with `--speed`).
- Loops the slowed video until its duration matches the audio duration.
- Replaces the video's original audio entirely. The original audio is never mixed in.
- Renders at 640x360, 25 fps, H.264 video with AAC audio.
- Centres vertical video on a blurred copy of itself so the 16:9 frame is filled, with no black bars and no cropping.
- Verifies the output duration and resolution after rendering, and reports the output size.

## Requirements

- Python 3.9 or later
- FFmpeg, with `ffmpeg` and `ffprobe` on PATH

Check that FFmpeg is installed:

```sh
ffmpeg -version
ffprobe -version
```

The tool has no third-party Python dependencies. It uses only the Python standard library and calls FFmpeg as a subprocess.

## Install

Clone the repository, then confirm the tool runs:

```sh
git clone https://github.com/kelapskelip/slowmo-video-tool.git
cd slowmo-video-tool
python3 slowmo.py --help
```

No installation step is needed. If you prefer, make the script executable:

```sh
chmod +x slowmo.py
./slowmo.py --help
```

## Usage

```sh
python3 slowmo.py --video INPUT.mp4 --audio ALBUM.mp4 --output OUT.mp4
```

### Examples

Slow a landscape clip to 0.5x and loop it to the length of a full album:

```sh
python3 slowmo.py \
  --video night-ride.mp4 \
  --audio denny-caknan-full-album.mp4 \
  --output denny-slowmo.mp4
```

Slow a vertical phone clip to 0.5x and loop it to the album length. The vertical video is centred with blurred sides:

```sh
python3 slowmo.py \
  --video vertical-clip.mp4 \
  --audio ajeng-febria-full-album.mp4 \
  --output ajeng-slowmo.mp4
```

Use a different speed, resolution, and frame rate:

```sh
python3 slowmo.py \
  --video clip.mp4 \
  --audio album.mp4 \
  --output out.mp4 \
  --speed 0.5 \
  --width 640 \
  --height 360 \
  --fps 25
```

## Options

| Option | Default | Description |
| --- | --- | --- |
| `--video` | — (required) | Input video file |
| `--audio` | — (required) | Input audio file, for example a full album. If the file is a video, only its audio stream is used. |
| `--output` | — (required) | Output video file |
| `--speed` | `0.5` | Video playback speed, between 0.1 and 1.0. At 0.5, a 4-second clip becomes 8 seconds. |
| `--width` | `640` | Output width in pixels |
| `--height` | `360` | Output height in pixels |
| `--fps` | `25` | Output frame rate |
| `--crf` | `23` | H.264 quality. Lower values are higher quality and larger. Increase it if the output is over 500 MB. |
| `--preset` | `medium` | x264 encoding preset. Slower presets are smaller at the same quality. |
| `--overwrite` | off | Overwrite the output file if it already exists |

## How the vertical blur works

The video is split into two copies. One copy is scaled up to fill the 640x360 frame and blurred with a Gaussian blur; this becomes the background. The other copy is scaled to fit inside the frame without cropping and centred on top of it.

This applies to any input aspect ratio. Landscape 16:9 video fills the frame directly, and vertical video fills the sides with its own blurred image instead of black bars.

## Notes and limits

- The output duration is set to the audio duration, to within half a second. The number of loops is calculated from the slowed video duration and the audio duration.
- The output target is under 500 MB. The actual size depends on the source material and the `--crf` value. The tool prints a warning if the output is over 500 MB, but does not fail.
- Rendering a one-hour video takes time. The time depends on the machine, the source resolution, and the `--preset` value.
- FFmpeg must be installed separately. The tool checks for `ffmpeg` and `ffprobe` at startup and exits with a clear error if either is missing.
- This tool is for local, single-file rendering. It does not upload, stream, or host videos.

## License

MIT. See [LICENSE](LICENSE).
