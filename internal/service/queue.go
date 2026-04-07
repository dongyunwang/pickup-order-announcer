package service

import (
	"context"
	"fmt"
	"log"

	"order-announcer/internal/audio"
)

type Queue struct {
	player *audio.Player
	logger *log.Logger
	items  chan []string
}

func NewQueue(player *audio.Player, logger *log.Logger, size int) *Queue {
	return &Queue{
		player: player,
		logger: logger,
		items:  make(chan []string, size),
	}
}

func (q *Queue) Enqueue(orders []string) error {
	job := append([]string(nil), orders...)

	select {
	case q.items <- job:
		return nil
	default:
		return fmt.Errorf("announcement queue is full")
	}
}

func (q *Queue) Run(ctx context.Context) {
	for {
		select {
		case <-ctx.Done():
			return
		case job := <-q.items:
			q.logger.Printf("playing orders %v", job)
			if err := q.player.PlayOrders(ctx, job); err != nil {
				q.logger.Printf("play orders %v: %v", job, err)
			}
		}
	}
}
