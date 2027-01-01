package report

import (
	"bytes"
	"encoding/json"
	"fmt"
	"strings"
	"testing"

	"github.com/orivstelq/faultline/internal/execute"
	"github.com/orivstelq/faultline/internal/scenario"
)

// Copied unchanged into the disposable audited-source benchmark snapshot.
func BenchmarkQualification(b *testing.B) {
	for _, n := range []int{2, 100, 1000} {
		widths := []int{1, 2}
		if n >= 32 {
			widths = []int{1, 8, 32}
		}
		for _, width := range widths {
			b.Run(fmt.Sprintf("n%d-c%d", n, width), func(b *testing.B) {
				doc := fmt.Sprintf(`version: 1
public_scenario: scale-contract
target: http://127.0.0.1
request: {method: POST, path: /events, expected_statuses: [200]}
execution:
  request_count: %d
  concurrency: %d
  limits: {request_timeout: 1s, overall_timeout: 5s, max_response_bytes: 4096}
verification: {path: /state}
state_assertions:
  - {public_id: observed, path: /received, equals: %d}
`, n, width, n)
				s, err := scenario.Parse(strings.NewReader(doc))
				if err != nil {
					b.Fatal(err)
				}
				p, err := execute.BuildPlan(s)
				if err != nil {
					b.Fatal(err)
				}
				r := Planned(s, p)
				r.FaultlineVersion = "0.2.0"
				data, err := json.Marshal(r)
				if err != nil {
					b.Fatal(err)
				}
				o := Describe(r)
				b.Run("Plan", func(b *testing.B) {
					for b.Loop() {
						if _, err := execute.BuildPlan(s); err != nil {
							b.Fatal(err)
						}
					}
				})
				b.Run("Import", func(b *testing.B) {
					for b.Loop() {
						if _, err := Read(b.Context(), bytes.NewReader(data)); err != nil {
							b.Fatal(err)
						}
					}
				})
				b.Run("Encode", func(b *testing.B) {
					for b.Loop() {
						if _, err := json.Marshal(r); err != nil {
							b.Fatal(err)
						}
					}
				})
				b.Run("Compare", func(b *testing.B) {
					for b.Loop() {
						_ = Compare(r, r)
					}
				})
				b.Run("Summarize4", func(b *testing.B) {
					items := []Overview{o, o, o, o}
					for b.Loop() {
						_ = Summarize(items, nil)
					}
				})
			})
		}
	}
}
