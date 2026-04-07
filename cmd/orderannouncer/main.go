package main

import (
	"context"
	"errors"
	"flag"
	"log"
	"os"
	"os/signal"
	"runtime"
	"syscall"

	"order-announcer/internal/audio"
	"order-announcer/internal/config"
	"order-announcer/internal/input"
	"order-announcer/internal/listener"
	"order-announcer/internal/service"
)

func main() {
	defaultConfig := "config.json"

	configPath := flag.String("config", defaultConfig, "path to config file")
	flag.Parse()

	logger := log.New(os.Stdout, "", log.LstdFlags)

	cfg, err := config.Load(*configPath)
	if err != nil {
		logger.Fatalf("load config: %v", err)
	}

	if runtime.GOOS != "darwin" {
		logger.Printf("warning: current runtime is %s; the target runtime for this program is macOS", runtime.GOOS)
	}

	player, err := audio.NewPlayer(cfg.Audio)
	if err != nil {
		logger.Fatalf("init audio player: %v", err)
	}

	queue := service.NewQueue(player, logger, cfg.QueueSize)

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	go queue.Run(ctx)

	logger.Printf("order announcer started")
	logger.Printf("capture numpad only: %t", cfg.Input.NumpadOnly)
	logger.Printf("press keypad Enter to submit, keypad Clear to clear current buffer")

	err = listener.Listen(ctx, cfg.Input, logger, func(raw string) {
		orders, parseErr := input.Parse(raw)
		if parseErr != nil {
			logger.Printf("invalid command %q: %v", raw, parseErr)
			return
		}

		if enqueueErr := queue.Enqueue(orders); enqueueErr != nil {
			logger.Printf("queue orders %v: %v", orders, enqueueErr)
			return
		}

		logger.Printf("queued orders: %v", orders)
	})
	if err != nil && !errors.Is(err, context.Canceled) {
		logger.Fatalf("listener stopped: %v", err)
	}
}
