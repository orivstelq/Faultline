//go:build js && wasm

// The static inspector exposes only import and comparison. No scenario runner
// or filesystem API is exported to JavaScript.
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"syscall/js"

	"github.com/orivstelq/faultline/internal/gate"
	"github.com/orivstelq/faultline/internal/report"
)

type member struct {
	Scenario string `json:"scenario"`
	Side     string `json:"side"`
	Text     string `json:"text"`
}
type result struct {
	Kind    string   `json:"kind,omitempty"`
	Text    string   `json:"text,omitempty"`
	Error   string   `json:"error,omitempty"`
	Members []member `json:"members,omitempty"`
}

func canonical(value any) string { data, _ := json.MarshalIndent(value, "", "  "); return string(data) }
func code(err error) string {
	if errors.Is(err, report.ErrIncompatible) {
		return "unsupported"
	}
	if errors.Is(err, report.ErrTooLarge) {
		return "too_large"
	}
	return "invalid"
}
func data(value js.Value, limit int) ([]byte, bool) {
	n := value.Get("byteLength").Int()
	if n < 1 || n > limit {
		return nil, false
	}
	b := make([]byte, n)
	return b, js.CopyBytesToGo(b, value) == n
}
func handle(_ js.Value, args []js.Value) any {
	ctx := context.Background()
	response := result{Error: "invalid"}
	if len(args) >= 2 {
		switch args[0].String() {
		case "validate":
			b, ok := data(args[1], gate.MaxDecisionBytes)
			if !ok {
				response.Error = "too_large"
				break
			}
			// Select only the document family; each family uses its strict Go importer.
			var header struct {
				SchemaVersion *int `json:"schema_version"`
				Version       *int `json:"version"`
			}
			if json.Unmarshal(b, &header) != nil {
				break
			}
			if header.SchemaVersion != nil {
				r, err := report.Read(ctx, bytes.NewReader(b))
				if err != nil {
					response.Error = code(err)
					break
				}
				response = result{Kind: "report", Text: canonical(r)}
			} else if header.Version != nil {
				d, err := gate.ReadDecision(ctx, bytes.NewReader(b))
				if err != nil {
					response.Error = code(err)
					break
				}
				response = result{Kind: "decision", Text: canonical(d)}
				for _, r := range d.Runs {
					if r.Baseline != nil {
						response.Members = append(response.Members, member{r.Scenario, "baseline", canonical(r.Baseline)})
					}
					if r.Candidate != nil {
						response.Members = append(response.Members, member{r.Scenario, "candidate", canonical(r.Candidate)})
					}
				}
			}
		case "compare":
			if len(args) != 3 {
				break
			}
			a, ok := data(args[1], report.MaxBytes)
			b, ok2 := data(args[2], report.MaxBytes)
			if !ok || !ok2 {
				response.Error = "too_large"
				break
			}
			base, err := report.Read(ctx, bytes.NewReader(a))
			if err != nil {
				response.Error = code(err)
				break
			}
			candidate, err := report.Read(ctx, bytes.NewReader(b))
			if err != nil {
				response.Error = code(err)
				break
			}
			response = result{Kind: "comparison", Text: canonical(report.Compare(base, candidate))}
		}
	}
	return canonical(response)
}
func main() { js.Global().Set("faultlineInspect", js.FuncOf(handle)); select {} }
