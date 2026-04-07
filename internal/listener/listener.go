package listener

import (
	"context"
	"fmt"
	"log"
	"strings"
	"unicode"

	hook "github.com/robotn/gohook"

	"order-announcer/internal/config"
)

type actionKind int

const (
	actionNone actionKind = iota
	actionAppend
	actionBackspace
	actionClear
	actionSubmit
)

type action struct {
	kind  actionKind
	value string
}

type buffer struct {
	value string
	max   int
}

func (b *buffer) append(token string) bool {
	if len(b.value)+len(token) > b.max {
		return false
	}
	b.value += token
	return true
}

func (b *buffer) backspace() {
	if len(b.value) == 0 {
		return
	}
	b.value = b.value[:len(b.value)-1]
}

func (b *buffer) clear() {
	b.value = ""
}

func (b *buffer) submit() (string, bool) {
	if strings.TrimSpace(b.value) == "" {
		b.value = ""
		return "", false
	}

	out := b.value
	b.value = ""
	return out, true
}

func Listen(ctx context.Context, cfg config.InputConfig, logger *log.Logger, onSubmit func(string)) error {
	events := hook.Start()
	defer hook.End()

	buf := buffer{max: cfg.MaxBufferLength}

	for {
		select {
		case <-ctx.Done():
			return ctx.Err()
		case ev, ok := <-events:
			if !ok {
				return nil
			}
			if ev.Kind != hook.KeyDown {
				continue
			}

			if cfg.LogKeys {
				logger.Printf("key event: raw=%d keycode=%d keychar=%s mapped=%q", ev.Rawcode, ev.Keycode, printableKeychar(ev.Keychar), hook.RawcodetoKeychar(ev.Rawcode))
			}

			act := translate(ev, cfg)
			switch act.kind {
			case actionAppend:
				if !buf.append(act.value) {
					logger.Printf("buffer is full, ignoring %q", act.value)
					continue
				}
				logger.Printf("buffer: %s", buf.value)
			case actionBackspace:
				buf.backspace()
				logger.Printf("buffer: %s", buf.value)
			case actionClear:
				buf.clear()
				logger.Printf("buffer cleared")
			case actionSubmit:
				raw, ok := buf.submit()
				if !ok {
					continue
				}
				logger.Printf("submit: %s", raw)
				onSubmit(raw)
			}
		}
	}
}

func translate(ev hook.Event, cfg config.InputConfig) action {
	keyName := hook.RawcodetoKeychar(ev.Rawcode)
	keyChar := string(ev.Keychar)

	if isEnter(keyName) {
		return action{kind: actionSubmit}
	}
	if isBackspace(keyName) {
		return action{kind: actionBackspace}
	}
	if isClear(keyName) {
		return action{kind: actionClear}
	}
	if keyName == "add" {
		return action{kind: actionAppend, value: "+"}
	}

	if digit, ok := normalizeDigit(keyName, cfg); ok {
		return action{kind: actionAppend, value: digit}
	}

	switch ev.Keychar {
	case '+':
		if !cfg.NumpadOnly || cfg.AcceptMainDigits {
			return action{kind: actionAppend, value: "+"}
		}
	case '\r', '\n':
		return action{kind: actionSubmit}
	case '\b':
		return action{kind: actionBackspace}
	default:
		if len(keyChar) == 1 && unicode.IsDigit(ev.Keychar) && (!cfg.NumpadOnly || cfg.AcceptMainDigits) {
			return action{kind: actionAppend, value: keyChar}
		}
	}

	return action{kind: actionNone}
}

func normalizeDigit(keyName string, cfg config.InputConfig) (string, bool) {
	switch keyName {
	case "numpad 0":
		return "0", true
	case "numpad 1":
		return "1", true
	case "numpad 2":
		return "2", true
	case "numpad 3":
		return "3", true
	case "numpad 4":
		return "4", true
	case "numpad 5":
		return "5", true
	case "numpad 6":
		return "6", true
	case "numpad 7":
		return "7", true
	case "numpad 8":
		return "8", true
	case "numpad 9":
		return "9", true
	}

	if cfg.NumpadOnly && !cfg.AcceptMainDigits {
		return "", false
	}

	switch keyName {
	case "0", "1", "2", "3", "4", "5", "6", "7", "8", "9":
		return keyName, true
	default:
		return "", false
	}
}

func isEnter(keyName string) bool {
	return keyName == "enter" || keyName == "numpad enter"
}

func isBackspace(keyName string) bool {
	return keyName == "backspace" || keyName == "delete"
}

func isClear(keyName string) bool {
	return keyName == "clear"
}

func printableKeychar(r rune) string {
	switch r {
	case 0:
		return "0"
	case '\r':
		return `\r`
	case '\n':
		return `\n`
	case '\b':
		return `\b`
	case hook.CharUndefined:
		return "undefined"
	default:
		if unicode.IsPrint(r) {
			return fmt.Sprintf("%q", string(r))
		}
		return fmt.Sprintf("U+%04X", r)
	}
}
