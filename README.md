# slowmo-video-tool

Start with a short clip and a full album. This script slows the clip to half speed, repeats it until it is exactly as long as the album, and swaps in the album audio in place of the clip's own sound. What comes out is an hour-long slow-motion video at 640x360, full 16:9, ready to upload.

A 4-second clip at 0.5x becomes 8 seconds. Repeating that slowed clip fills a 12-second track, a 60-minute album, or anything in between — the output length is always the audio length, to within half a second.

## A typical run

The simplest form takes a video, an album, and a destination:

```sh
python3 slowmo.py --video INPUT.mp4 --audio ALBUM.mp4 --output OUT.mp4
```

Slow a landscape night-ride clip to the length of a full album:

```sh
python3 slowmo.py \
  --video night-ride.mp4 \
  --audio denny-caknan-full-album.mp4 \
  --output denny-slowmo.mp4
```

Slow a vertical phone clip the same way. The vertical picture is centred, with its sides filled by a blurred copy of itself, so the frame stays full 16:9:

```sh
python3 slowmo.py \
  --video vertical-clip.mp4 \
  --audio ajeng-febria-full-album.mp4 \
  --output ajeng-slowmo.mp4
```

Change the speed, size, and frame rate when you need to:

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

## How the picture is put together

The video is slowed with `setpts`, then looped with `-stream_loop` enough times to cover the audio, and trimmed with `-t` to the audio duration. Only two streams are mapped into the output: the slowed video from the first input, and the audio from the second. The clip's original audio is never used, and never mixed in.

For the picture, the slowed video is split in two. One copy is scaled up to fill the 640x360 frame and blurred with a Gaussian blur; that is the background. The other copy is scaled to fit inside the frame without cropping and centred on top of it. Landscape 16:9 video fills the frame directly; vertical video fills the sides with its own blurred image instead of black bars.

After rendering, the script checks the result with `ffprobe` and reports the duration, resolution, and file size. If the duration or the resolution does not match what was asked for, it fails with a clear message instead of leaving a bad file in place.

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

## Before you run it

Python 3.9 or later, and FFmpeg with `ffmpeg` and `ffprobe` on PATH:

```sh
ffmpeg -version
ffprobe -version
```

There are no third-party Python packages to install. The script uses only the Python standard library and calls FFmpeg as a subprocess. It checks for `ffmpeg` and `ffprobe` at startup and stops with a clear error if either is missing.

Clone the repository and confirm the script runs:

```sh
git clone https://github.com/kelapskelip/slowmo-video-tool.git
cd slowmo-video-tool
python3 slowmo.py --help
```

No installation step is needed. To run it as `./slowmo.py`, make it executable first with `chmod +x slowmo.py`.

## When it will not do what you expect

- The output is aimed at staying under 500 MB. The actual size depends on the source material and the `--crf` value. The script prints a warning if the output is over 500 MB, but does not fail.
- Rendering a one-hour video takes time. How long depends on the machine, the source resolution, and the `--preset` value.
- The output is a single local file. This script does not upload, stream, or host videos.

License: MIT. See [LICENSE](LICENSE).
