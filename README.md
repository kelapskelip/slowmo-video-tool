# slowmo-video-tool

An album runs for an hour. The clip you filmed on the ride home runs for
four minutes. This tool closes that gap by stretching time: it slows the
clip to half speed, repeats the slowed footage until it covers the album
exactly, and puts the album in place of the clip's own sound. The result
is a full-length slow-motion video at 640x360, ready to upload.

The audio decides how long the output is, never the video. A 4-second
clip at 0.5x becomes 8 seconds; looped, it fills a 12-second track or a
60-minute album with the same command. The clip's original audio is not
mixed in at a lower volume or kept underneath — it is gone, replaced
entirely by the album.

## Download

Prebuilt binaries are on the
[Releases page](https://github.com/kelapskelip/slowmo-video-tool/releases):

- `slowmo-video-tool-linux-amd64` — Linux, 64-bit Intel/AMD
- `slowmo-video-tool-linux-arm64` — Linux, 64-bit ARM
- `slowmo-video-tool-windows-amd64.exe` — Windows, 64-bit Intel/AMD
- `slowmo-video-tool-darwin-amd64` — macOS, 64-bit Intel
- `slowmo-video-tool-darwin-arm64` — macOS, Apple Silicon

Check a download against `sha256sums.txt` in the same release with
`sha256sum -c sha256sums.txt`. On Linux and macOS, make the file
executable first with `chmod +x slowmo-video-tool-*`. FFmpeg is required
separately: the binary drives `ffmpeg` and `ffprobe`, it does not bundle
them.

## Stretching a clip

```sh
./slowmo-video-tool --video night-ride.mp4 --audio full-album.mp4 --output slowmo.mp4
```

That is the whole job. The defaults are the ones this tool was built
around: 0.5x speed, 640x360, 25 fps, CRF 23. A vertical phone clip works
the same way — the picture is centred and its sides are filled with a
blurred copy of itself, so the frame stays full 16:9 with no black bars
and nothing cropped away.

When the defaults are not what you want:

```sh
./slowmo-video-tool \
  --video clip.mp4 \
  --audio album.mp4 \
  --output out.mp4 \
  --speed 0.5 \
  --width 640 \
  --height 360 \
  --fps 25
```

## What happens inside

The video is slowed with `setpts`, looped with `-stream_loop` enough
times to cover the audio, and trimmed to the audio duration. Only two
streams reach the output: the slowed video from the first input and the
audio from the second. If the album file is a video, only its audio
stream is taken.

The picture is built from two copies of the slowed video. One is scaled
to fill the frame and blurred; the other is scaled to fit inside the
frame without cropping and centred on top. A landscape 16:9 clip fills
the frame directly, and a vertical clip fills its own sides.

After rendering, the output is checked with `ffprobe`. Duration must
match the audio to within half a second and the resolution must be the
one requested; otherwise the run fails with a clear message rather than
leaving a bad file behind. A warning is printed if the result is over
500 MB, which is the size this tool aims to stay under — raise `--crf`
if it happens.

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
| `--crf` | `23` | H.264 quality. Lower values are higher quality and larger. |
| `--preset` | `medium` | x264 encoding preset. Slower presets are smaller at the same quality. |
| `--overwrite` | off | Overwrite the output file if it already exists |

## Building it yourself

Go 1.22 or later, and FFmpeg with `ffmpeg` and `ffprobe` on PATH:

```sh
git clone https://github.com/kelapskelip/slowmo-video-tool.git
cd slowmo-video-tool
go build -o slowmo-video-tool .
./slowmo-video-tool --help
```

The program uses only the Go standard library, so the build works
offline once the Go toolchain is installed. It checks for `ffmpeg` and
`ffprobe` at startup and stops with a clear error if either is missing.

Rendering an hour-long video takes time; how much depends on the
machine, the source resolution, and the `--preset` value. The output is
a single local file — this tool does not upload, stream, or host videos.

License: MIT. See [LICENSE](LICENSE).
