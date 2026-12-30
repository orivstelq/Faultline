package report

import (
	"bytes"
	"encoding/json"
	"fmt"
	"github.com/orivstelq/faultline/internal/execute"
	"github.com/orivstelq/faultline/internal/scenario"
	"strings"
	"testing"
)

func BenchmarkWorkbench(b *testing.B) {
	for _, n := range []int{2, 1000} {
		b.Run(fmt.Sprint(n), func(b *testing.B) {
			var doc strings.Builder
			fmt.Fprintf(&doc, `version: 1
target: http://127.0.0.1
request: {method: POST, path: /events}
execution:
  request_count: %d
  concurrency: 2
  schedule: {seed: 42, max_jitter: 50ms}
  limits: {request_timeout: 1s, overall_timeout: 5s, max_response_bytes: 4096}
verification: {path: /state}
state_assertions:
`, n)
			for i := range n {
				fmt.Fprintf(&doc, "  - {path: /lines/%d/count, equals: 1}\n", i)
			}
			s, err := scenario.Parse(strings.NewReader(doc.String()))
			if err != nil {
				b.Fatal(err)
			}
			p, err := execute.BuildPlan(s)
			if err != nil {
				b.Fatal(err)
			}
			r := Planned(s, p)
			r.FaultlineVersion = "0.1.0"
			data, _ := json.Marshal(r)
			pretty, _ := json.MarshalIndent(r, "", "  ")
			b.Run("Parse", func(b *testing.B) {
				for b.Loop() {
					if _, err := scenario.Parse(strings.NewReader(doc.String())); err != nil {
						b.Fatal(err)
					}
				}
			})
			b.Run("Plan", func(b *testing.B) {
				for b.Loop() {
					if _, err := execute.BuildPlan(s); err != nil {
						b.Fatal(err)
					}
				}
			})
			for _, input := range []struct {
				name string
				data []byte
			}{{"Import", data}, {"Pretty", pretty}} {
				b.Run(input.name, func(b *testing.B) {
					for b.Loop() {
						if _, err := Read(b.Context(), bytes.NewReader(input.data)); err != nil {
							b.Fatal(err)
						}
					}
				})
			}
			b.Run("Encode", func(b *testing.B) {
				for b.Loop() {
					if _, err := json.Marshal(r); err != nil {
						b.Fatal(err)
					}
				}
			})
		})
	}
}
