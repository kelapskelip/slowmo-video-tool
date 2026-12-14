// Command slowmo-video-tool builds a long slow-motion video from a
// short clip and a full audio track, for example a full album.
//
// The clip is slowed down, looped until it is exactly as long as the
// audio, and its original audio is replaced entirely by the audio
// file. The output is 640x360, full 16:9, with no black bars and no
// cropping. Vertical input is centred on a blurred copy of itself so
// it fills the 16:9 frame.
//
// Usage:
//
//	slowmo-video-tool --video INPUT.mp4 --audio ALBUM.mp4 --output OUT.mp4
//
// Requirements: ffmpeg and ffprobe on PATH. No other dependencies;
// this program uses only the Go standard library.
package main

import (
	"flag"
	"fmt"
	"math"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
)

const (
	defaultSpeed        = 0.5
	defaultWidth        = 640
	defaultHeight       = 360
	defaultFPS          = 25
	defaultCRF          = 23
	defaultPreset       = "medium"
	defaultAudioBitrate = "192k"
	// sizeWarningMB is the size above which the tool warns. It does
	// not hard-fail on large output, because the final size depends
	// on the source material.
	sizeWarningMB = 500
	// durationTolerance is the acceptable difference, in seconds,
	// between the output duration and the audio duration.
	durationTolerance = 0.5
)

func fail(message string) {
	fmt.Fprintf(os.Stderr, "Error: %s\n", message)
	os.Exit(1)
}

func checkDependencies() {
	var missing []string
	for _, name := range []string{"ffmpeg", "ffprobe"} {
		if _, err := exec.LookPath(name); err != nil {
			missing = append(missing, name)
		}
	}
	if len(missing) > 0 {
		fail("ffmpeg is required but not found: " + strings.Join(missing, ", ") +
			" is missing from PATH. Install FFmpeg, then try again. " +
			"See https://ffmpeg.org/download.html")
	}
}

func probeDuration(path string) float64 {
	out, err := exec.Command("ffprobe", "-v", "error",
		"-show_entries", "format=duration",
		"-of", "default=noprint_wrappers=1:nokey=1", path).Output()
	if err != nil {
		fail(fmt.Sprintf("Could not read duration of %s", path))
	}
	d, err := strconv.ParseFloat(strings.TrimSpace(string(out)), 64)
	if err != nil {
		fail(fmt.Sprintf("Could not parse duration of %s: %q", path, strings.TrimSpace(string(out))))
	}
	return d
}

func probeVideo(path string) map[string]string {
	out, err := exec.Command("ffprobe", "-v", "error",
		"-select_streams", "v:0",
		"-show_entries", "stream=width,height",
		"-show_entries", "format=duration",
		"-of", "default=noprint_wrappers=1", path).Output()
	if err != nil {
		fail(fmt.Sprintf("Could not verify output %s", path))
	}
	values := map[string]string{}
	for _, line := range strings.Split(string(out), "\n") {
		if k, v, ok := strings.Cut(line, "="); ok {
			values[strings.TrimSpace(k)] = strings.TrimSpace(v)
		}
	}
	return values
}

func hasAudioStream(path string) bool {
	out, err := exec.Command("ffprobe", "-v", "error",
		"-select_streams", "a",
		"-show_entries", "stream=index",
		"-of", "csv=p=0", path).Output()
	return err == nil && strings.TrimSpace(string(out)) != ""
}

// buildVideoFilter builds the filter graph. The slowed video is split
// into two copies: one scaled up to fill the frame and blurred as the
// background, the other scaled to fit inside the frame without
// cropping and centred on top. setpts slows the video down: at speed
// 0.5 each frame lasts twice as long.
func buildVideoFilter(width, height int, speed float64, fps int) string {
	return fmt.Sprintf(
		"[0:v]setpts=PTS/%g,split=2[bg][fg];"+
			"[bg]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,gblur=sigma=20[bg];"+
			"[fg]scale=%d:%d:force_original_aspect_ratio=decrease[fg];"+
			"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,format=yuv420p,fps=%d[v]",
		speed, width, height, width, height, width, height, fps)
}

func main() {
	video := flag.String("video", "", "Input video file (required)")
	audio := flag.String("audio", "", "Input audio file, for example a full album (required)")
	output := flag.String("output", "", "Output video file, for example out.mp4 (required)")
	speed := flag.Float64("speed", defaultSpeed, "Playback speed for the video, between 0.1 and 1.0. At 0.5, a 4-second clip becomes 8 seconds")
	width := flag.Int("width", defaultWidth, "Output width in pixels")
	height := flag.Int("height", defaultHeight, "Output height in pixels")
	fps := flag.Int("fps", defaultFPS, "Output frame rate")
	crf := flag.Int("crf", defaultCRF, "H.264 quality (lower is better)")
	preset := flag.String("preset", defaultPreset, "x264 encoding preset")
	overwrite := flag.Bool("overwrite", false, "Overwrite the output file if it already exists")
	flag.Parse()

	if *video == "" || *audio == "" || *output == "" {
		fmt.Fprintln(os.Stderr, "Error: --video, --audio and --output are all required")
		flag.Usage()
		os.Exit(1)
	}
	checkDependencies()
	if *speed < 0.1 || *speed > 1.0 {
		fail("--speed must be between 0.1 and 1.0")
	}
	if *width <= 0 || *height <= 0 {
		fail("--width and --height must be positive")
	}
	if *fps <= 0 {
		fail("--fps must be positive")
	}
	if _, err := os.Stat(*video); err != nil {
		fail(fmt.Sprintf("Video file not found: %s", *video))
	}
	if _, err := os.Stat(*audio); err != nil {
		fail(fmt.Sprintf("Audio file not found: %s", *audio))
	}
	if !hasAudioStream(*audio) {
		fail(fmt.Sprintf("No audio stream found in: %s", *audio))
	}
	if _, err := os.Stat(*output); err == nil && !*overwrite {
		fail(fmt.Sprintf("Output already exists: %s (use --overwrite to replace it)", *output))
	}
	if dir := filepath.Dir(*output); dir != "." && dir != "" {
		if err := os.MkdirAll(dir, 0o755); err != nil {
			fail(fmt.Sprintf("Could not create output directory %s: %v", dir, err))
		}
	}

	videoDuration := probeDuration(*video)
	audioDuration := probeDuration(*audio)
	if videoDuration <= 0 {
		fail(fmt.Sprintf("Video duration is zero or unreadable: %s", *video))
	}
	if audioDuration <= 0 {
		fail(fmt.Sprintf("Audio duration is zero or unreadable: %s", *audio))
	}

	slowedDuration := videoDuration / *speed
	loops := int(math.Max(1, math.Ceil(audioDuration/slowedDuration)))
	fmt.Printf("Video: %s (%.2fs)\n", *video, videoDuration)
	fmt.Printf("Audio: %s (%.2fs)\n", *audio, audioDuration)
	fmt.Printf("Speed: %gx, slowed video: %.2fs, loops: %d\n", *speed, slowedDuration, loops)
	fmt.Printf("Output: %s (%dx%d, %d fps)\n", *output, *width, *height, *fps)

	overwriteFlag := "-n"
	if *overwrite {
		overwriteFlag = "-y"
	}
	// -stream_loop repeats the video input before it is slowed down,
	// so the slowed clip repeats enough times to cover the audio.
	// -t trims the result to exactly the audio duration. The video
	// stream comes from input 0, the audio stream from input 1 only;
	// the original audio of the video is never used.
	args := []string{
		overwriteFlag,
		"-stream_loop", strconv.Itoa(loops - 1),
		"-i", *video,
		"-i", *audio,
		"-filter_complex", buildVideoFilter(*width, *height, *speed, *fps),
		"-map", "[v]",
		"-map", "1:a:0",
		"-t", fmt.Sprintf("%.3f", audioDuration),
		"-c:v", "libx264",
		"-preset", *preset,
		"-crf", strconv.Itoa(*crf),
		"-pix_fmt", "yuv420p",
		"-c:a", "aac",
		"-b:a", defaultAudioBitrate,
		"-movflags", "+faststart",
		*output,
	}
	fmt.Println("Rendering with FFmpeg...")
	cmd := exec.Command("ffmpeg", args...)
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	if err := cmd.Run(); err != nil {
		fail("FFmpeg failed. Re-run with the same arguments to see the " +
			"full FFmpeg output, or check that the input files are valid.")
	}

	info := probeVideo(*output)
	outDuration, _ := strconv.ParseFloat(info["duration"], 64)
	outWidth, _ := strconv.Atoi(info["width"])
	outHeight, _ := strconv.Atoi(info["height"])
	fi, err := os.Stat(*output)
	if err != nil {
		fail(fmt.Sprintf("Could not stat output %s: %v", *output, err))
	}
	sizeMB := float64(fi.Size()) / (1024 * 1024)

	fmt.Printf("Done: %s\n", *output)
	fmt.Printf("Duration: %.2fs (audio: %.2fs)\n", outDuration, audioDuration)
	fmt.Printf("Resolution: %dx%d\n", outWidth, outHeight)
	fmt.Printf("Size: %.1f MB\n", sizeMB)

	var problems []string
	if math.Abs(outDuration-audioDuration) > durationTolerance {
		problems = append(problems, fmt.Sprintf("duration differs from the audio by more than %gs", durationTolerance))
	}
	if outWidth != *width || outHeight != *height {
		problems = append(problems, fmt.Sprintf("resolution is %dx%d, expected %dx%d", outWidth, outHeight, *width, *height))
	}
	if len(problems) > 0 {
		fail("Verification failed: " + strings.Join(problems, "; "))
	}
	if sizeMB > sizeWarningMB {
		fmt.Printf("Warning: output is over %d MB. Consider a higher --crf value or a shorter audio track.\n", sizeWarningMB)
	}
	fmt.Println("Verification passed.")
}
