package audio

import (
	"context"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"time"

	"order-announcer/internal/config"
)

type Player struct {
	ffmpegCommand string
	ffplayCommand string
	chimeFile     string
	prefixFile    string
	suffixFile    string
	numbersDir    string
	numberExt     string
	tempDir       string
	orderGap      time.Duration
}

func NewPlayer(cfg config.AudioConfig) (*Player, error) {
	player := &Player{
		ffmpegCommand: cfg.FFmpegCommand,
		ffplayCommand: cfg.FFplayCommand,
		chimeFile:     cfg.ChimeFile,
		prefixFile:    cfg.PrefixFile,
		suffixFile:    cfg.SuffixFile,
		numbersDir:    cfg.NumbersDir,
		numberExt:     cfg.NumberExt,
		tempDir:       cfg.TempDir,
		orderGap:      time.Duration(cfg.OrderGapMS) * time.Millisecond,
	}

	if player.ffmpegCommand == "" {
		return nil, fmt.Errorf("ffmpeg command is empty")
	}
	if player.ffplayCommand == "" {
		return nil, fmt.Errorf("ffplay command is empty")
	}

	return player, nil
}

func (p *Player) PlayOrders(ctx context.Context, orders []string) error {
	if len(orders) == 0 {
		return fmt.Errorf("no orders to play")
	}

	segments := make([]string, 0, len(orders)+3)
	if p.chimeFile != "" {
		segments = append(segments, p.chimeFile)
	}
	segments = append(segments, p.prefixFile)
	for _, order := range orders {
		segments = append(segments, filepath.Join(p.numbersDir, order+p.numberExt))
	}
	segments = append(segments, p.suffixFile)

	for _, segment := range segments {
		if _, err := os.Stat(segment); err != nil {
			return fmt.Errorf("audio file %s: %w", segment, err)
		}
	}

	if err := os.MkdirAll(p.tempDir, 0o755); err != nil {
		return fmt.Errorf("create temp dir %s: %w", p.tempDir, err)
	}

	tempFile, err := os.CreateTemp(p.tempDir, "orders-*.wav")
	if err != nil {
		return fmt.Errorf("create temp output: %w", err)
	}
	tempPath := tempFile.Name()
	if err := tempFile.Close(); err != nil {
		return fmt.Errorf("close temp output %s: %w", tempPath, err)
	}
	defer os.Remove(tempPath)

	if err := p.concatFiles(ctx, tempPath, segments); err != nil {
		return err
	}
	if err := p.playFile(ctx, tempPath); err != nil {
		return err
	}

	if p.orderGap > 0 {
		if err := sleepContext(ctx, p.orderGap); err != nil {
			return err
		}
	}

	return nil
}

func (p *Player) concatFiles(ctx context.Context, outputPath string, segments []string) error {
	args := []string{
		"-hide_banner",
		"-loglevel", "error",
		"-y",
	}

	for _, segment := range segments {
		args = append(args, "-i", segment)
	}

	filter := ""
	for i := range segments {
		filter += fmt.Sprintf("[%d:a]", i)
	}

	args = append(args,
		"-filter_complex", fmt.Sprintf("%sconcat=n=%d:v=0:a=1[out]", filter, len(segments)),
		"-map", "[out]",
		outputPath,
	)

	cmd := exec.CommandContext(ctx, p.ffmpegCommand, args...)
	output, err := cmd.CombinedOutput()
	if err != nil {
		return fmt.Errorf("concat audio with %s: %w (%s)", p.ffmpegCommand, err, string(output))
	}

	return nil
}

func (p *Player) playFile(ctx context.Context, path string) error {
	cmd := exec.CommandContext(ctx, p.ffplayCommand,
		"-nodisp",
		"-autoexit",
		"-loglevel", "error",
		path,
	)
	output, err := cmd.CombinedOutput()
	if err != nil {
		return fmt.Errorf("play %s with %s: %w (%s)", path, p.ffplayCommand, err, string(output))
	}

	return nil
}

func sleepContext(ctx context.Context, d time.Duration) error {
	timer := time.NewTimer(d)
	defer timer.Stop()

	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-timer.C:
		return nil
	}
}
