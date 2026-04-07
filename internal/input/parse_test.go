package input

import "testing"

func TestParse(t *testing.T) {
	t.Parallel()

	tests := []struct {
		name    string
		raw     string
		want    []string
		wantErr bool
	}{
		{
			name: "single order",
			raw:  "101",
			want: []string{"101"},
		},
		{
			name: "multiple orders",
			raw:  "101+205+333",
			want: []string{"101", "205", "333"},
		},
		{
			name: "spaces around command",
			raw:  " 101+205 ",
			want: []string{"101", "205"},
		},
		{
			name:    "empty command",
			raw:     "",
			wantErr: true,
		},
		{
			name:    "too short",
			raw:     "99",
			wantErr: true,
		},
		{
			name:    "out of range",
			raw:     "100",
			wantErr: true,
		},
		{
			name:    "double plus",
			raw:     "101++202",
			wantErr: true,
		},
	}

	for _, tt := range tests {
		tt := tt
		t.Run(tt.name, func(t *testing.T) {
			t.Parallel()

			got, err := Parse(tt.raw)
			if tt.wantErr {
				if err == nil {
					t.Fatalf("expected error for %q", tt.raw)
				}
				return
			}

			if err != nil {
				t.Fatalf("Parse(%q) returned error: %v", tt.raw, err)
			}
			if len(got) != len(tt.want) {
				t.Fatalf("Parse(%q) length mismatch: got %v want %v", tt.raw, got, tt.want)
			}
			for i := range got {
				if got[i] != tt.want[i] {
					t.Fatalf("Parse(%q)[%d] = %q, want %q", tt.raw, i, got[i], tt.want[i])
				}
			}
		})
	}
}
