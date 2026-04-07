package input

import (
	"fmt"
	"strconv"
	"strings"
)

func Parse(raw string) ([]string, error) {
	trimmed := strings.TrimSpace(raw)
	if trimmed == "" {
		return nil, fmt.Errorf("empty command")
	}

	parts := strings.Split(trimmed, "+")
	orders := make([]string, 0, len(parts))

	for _, part := range parts {
		token := strings.TrimSpace(part)
		if len(token) != 3 {
			return nil, fmt.Errorf("order %q is not a three-digit code", token)
		}

		number, err := strconv.Atoi(token)
		if err != nil {
			return nil, fmt.Errorf("order %q is not numeric", token)
		}
		if number < 101 || number > 999 {
			return nil, fmt.Errorf("order %q is out of range 101-999", token)
		}

		orders = append(orders, token)
	}

	return orders, nil
}
