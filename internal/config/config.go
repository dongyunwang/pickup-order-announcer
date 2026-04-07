package config

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
)

type Config struct {
	QueueSize int         `json:"queue_size"`
	Input     InputConfig `json:"input"`
	Audio     AudioConfig `json:"audio"`
}

type InputConfig struct {
	NumpadOnly       bool `json:"numpad_only"`
	AcceptMainDigits bool `json:"accept_main_digits"`
	MaxBufferLength  int  `json:"max_buffer_length"`
	LogKeys          bool `json:"log_keys"`
}

type AudioConfig struct {
	FFmpegCommand string `json:"ffmpeg_command"`
	FFplayCommand string `json:"ffplay_command"`
	ChimeFile     string `json:"chime_file"`
	PrefixFile    string `json:"prefix_file"`
	SuffixFile    string `json:"suffix_file"`
	NumbersDir    string `json:"numbers_dir"`
	NumberExt     string `json:"number_ext"`
	TempDir       string `json:"temp_dir"`
	OrderGapMS    int    `json:"order_gap_ms"`
}

func Default() Config {
	return Config{
		QueueSize: 32,
		Input: InputConfig{
			NumpadOnly:       true,
			AcceptMainDigits: true,
			MaxBufferLength:  128,
			LogKeys:          true,
		},
		Audio: AudioConfig{
			FFmpegCommand: "ffmpeg",
			FFplayCommand: "ffplay",
			ChimeFile:     "",
			PrefixFile:    "./audio/prefix.wav",
			SuffixFile:    "./audio/suffix.wav",
			NumbersDir:    "./audio/numbers",
			NumberExt:     ".wav",
			TempDir:       "./tmp",
			OrderGapMS:    300,
		},
	}
}

func Load(path string) (Config, error) {
	cfg := Default()

	data, err := os.ReadFile(path)
	if err != nil {
		if os.IsNotExist(err) {
			return cfg, nil
		}
		return Config{}, fmt.Errorf("read %s: %w", path, err)
	}

	if err := json.Unmarshal(data, &cfg); err != nil {
		return Config{}, fmt.Errorf("decode %s: %w", path, err)
	}

	if cfg.QueueSize <= 0 {
		cfg.QueueSize = 32
	}
	if cfg.Input.MaxBufferLength <= 0 {
		cfg.Input.MaxBufferLength = 128
	}
	if cfg.Audio.FFmpegCommand == "" {
		cfg.Audio.FFmpegCommand = "ffmpeg"
	}
	if cfg.Audio.FFplayCommand == "" {
		cfg.Audio.FFplayCommand = "ffplay"
	}
	if cfg.Audio.NumberExt == "" {
		cfg.Audio.NumberExt = ".wav"
	}

	baseDir := filepath.Dir(path)
	cfg.Audio.ChimeFile = resolvePath(baseDir, cfg.Audio.ChimeFile)
	cfg.Audio.PrefixFile = resolvePath(baseDir, cfg.Audio.PrefixFile)
	cfg.Audio.SuffixFile = resolvePath(baseDir, cfg.Audio.SuffixFile)
	cfg.Audio.NumbersDir = resolvePath(baseDir, cfg.Audio.NumbersDir)
	cfg.Audio.TempDir = resolvePath(baseDir, cfg.Audio.TempDir)

	return cfg, nil
}

func resolvePath(baseDir, value string) string {
	if value == "" || filepath.IsAbs(value) {
		return value
	}
	return filepath.Clean(filepath.Join(baseDir, value))
}
