package gate

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/orivstelq/faultline/internal/demo"
	"github.com/orivstelq/faultline/internal/scenario"
)

func sourceFor(t *testing.T, dir, name, origin string) Source {
	t.Helper()
	data, err := os.ReadFile("../../examples/effects.yaml")
	if err != nil {
		t.Fatal(err)
	}
	data = []byte(strings.ReplaceAll(string(data), "http://127.0.0.1:8086", origin))
	if err := os.WriteFile(filepath.Join(dir, name), data, 0600); err != nil {
		t.Fatal(err)
	}
	digest := sha256.Sum256(data)
	return Source{Path: name, SHA256: hex.EncodeToString(digest[:])}
}

func policyFor(t *testing.T, dir string, src Source) Policy {
	t.Helper()
	s, err := scenario.Load(filepath.Join(dir, src.Path))
	if err != nil {
		t.Fatal(err)
	}
	c := Contract{ID: string(*s.PublicScenario), Revision: "review-v1", Candidate: src, RequestCount: int(s.Execution.RequestCount)}
	for _, a := range s.StateAssertions {
		c.Assertions = append(c.Assertions, Requirement{ID: a.PublicID, Role: "invariant", Operator: a.Op()})
	}
	return Policy{Version: 1, Comparison: "none", Runs: []Contract{c}}
}

func writePolicy(t *testing.T, dir string, p Policy) string {
	t.Helper()
	data, err := json.Marshal(p)
	if err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(dir, "policy.json")
	if err := os.WriteFile(path, data, 0600); err != nil {
		t.Fatal(err)
	}
	return path
}

func TestAbsoluteAndComparisonPolicy(t *testing.T) {
	for _, tc := range []struct {
		name, comparison    string
		candidate, baseline demo.Mode
		status              string
		code                int
	}{
		{"correct", "none", demo.Balanced, "", Pass, 0},
		{"compensated", "none", demo.Compensated, "", Fail, 3},
		{"advisory absent", "advisory", demo.Balanced, "", Pass, 0},
		{"required absent", "required", demo.Balanced, "", Inconclusive, 4},
		{"required fail without baseline", "required", demo.Compensated, "", Fail, 3},
		{"required failing baseline corrected", "required", demo.Balanced, demo.Compensated, Pass, 0},
		{"required both fail", "required", demo.Compensated, demo.Compensated, Fail, 3},
		{"advisory candidate fails", "advisory", demo.Compensated, demo.Balanced, Fail, 3},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dir := t.TempDir()
			candidate := httptest.NewServer(demo.NewHandler(tc.candidate))
			defer candidate.Close()
			p := policyFor(t, dir, sourceFor(t, dir, "candidate.yaml", candidate.URL))
			p.Comparison = tc.comparison
			if tc.baseline != "" {
				base := httptest.NewServer(demo.NewHandler(tc.baseline))
				defer base.Close()
				src := sourceFor(t, dir, "base.yaml", base.URL)
				p.Runs[0].Baseline = &src
			}
			d := Evaluate(context.Background(), writePolicy(t, dir, p))
			if d.Status != tc.status || d.ExitCode != tc.code {
				t.Fatalf("got %s/%d: %+v", d.Status, d.ExitCode, d.Reasons)
			}
			r := d.Runs[0].Candidate
			if r.Counts.ReadsCompleted != 12 || r.Counts.StatusMismatches != 0 {
				t.Fatal(r.Counts)
			}
			for _, a := range r.Verification.Assertions[:5] {
				if a.Outcome != "matched" {
					t.Fatal(a)
				}
			}
			if tc.baseline == demo.Compensated && tc.candidate == demo.Balanced && d.Runs[0].Comparison != "observed_improvement" {
				t.Fatal(d.Runs[0].Comparison)
			}
		})
	}
}

func TestReviewAndMembership(t *testing.T) {
	for _, tc := range []struct {
		name   string
		mutate func(*Policy)
	}{
		{"missing run", func(p *Policy) { p.Runs = nil }},
		{"duplicate run", func(p *Policy) { p.Runs = append(p.Runs, p.Runs[0]) }},
		{"wrong revision", func(p *Policy) { p.Runs[0].Revision = "" }},
		{"wrong digest", func(p *Policy) { p.Runs[0].Candidate.SHA256 = strings.Repeat("0", 64) }},
		{"wrong count", func(p *Policy) { p.Runs[0].RequestCount-- }},
		{"wrong ID", func(p *Policy) { p.Runs[0].ID = "other" }},
		{"missing assertion", func(p *Policy) { p.Runs[0].Assertions = p.Runs[0].Assertions[:1] }},
		{"duplicate assertion", func(p *Policy) { p.Runs[0].Assertions[1] = p.Runs[0].Assertions[0] }},
		{"wrong role", func(p *Policy) { p.Runs[0].Assertions[0].Role = "completion" }},
		{"wrong operator", func(p *Policy) { p.Runs[0].Assertions[0].Operator = "gte" }},
		{"stale report path", func(p *Policy) { p.Runs[0].Candidate.Path = "../../docs/fixtures/inventory.json" }},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dir := t.TempDir()
			p := policyFor(t, dir, sourceFor(t, dir, "candidate.yaml", "http://127.0.0.1:1"))
			tc.mutate(&p)
			d := Evaluate(context.Background(), writePolicy(t, dir, p))
			want, code := Error, 1
			if tc.name == "wrong digest" {
				want, code = Inconclusive, 4
			}
			if d.Status != want || d.ExitCode != code || len(d.Runs) != 0 {
				t.Fatalf("unexpected decision %+v", d)
			}
		})
	}
}

func TestStrictPolicyAndCancellation(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "policy.json")
	for _, data := range []string{`{"version":1,"version":1}`, `{"Version":1,"comparison":"none","runs":[]}`, `{"version":1,"comparison":"none","runs":[],"unknown":true}`} {
		if err := os.WriteFile(path, []byte(data), 0600); err != nil {
			t.Fatal(err)
		}
		if d := Evaluate(context.Background(), path); d.Status != Error {
			t.Fatal(d)
		}
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if d := Evaluate(ctx, path); d.Status != Canceled || d.ExitCode != 130 {
		t.Fatal(d)
	}
}

func TestRequiredIncompatibleBaselineAndInfrastructure(t *testing.T) {
	dir := t.TempDir()
	candidate := httptest.NewServer(demo.NewHandler(demo.Balanced))
	defer candidate.Close()
	base := httptest.NewServer(demo.NewHandler(demo.Balanced))
	defer base.Close()
	p := policyFor(t, dir, sourceFor(t, dir, "candidate.yaml", candidate.URL))
	baseline := sourceFor(t, dir, "base.yaml", base.URL)
	path := filepath.Join(dir, baseline.Path)
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	// Same IDs, roles, operators and plan, but a changed private operand.
	data = []byte(strings.Replace(string(data), "equals: 2}", "equals: 3}", 1))
	if err := os.WriteFile(path, data, 0600); err != nil {
		t.Fatal(err)
	}
	digest := sha256.Sum256(data)
	baseline.SHA256 = hex.EncodeToString(digest[:])
	p.Runs[0].Baseline = &baseline
	p.Comparison = "required"
	decision := Evaluate(context.Background(), writePolicy(t, dir, p))
	if decision.Status != Inconclusive || decision.Runs[0].Baseline != nil {
		t.Fatal(decision)
	}

	unavailable := httptest.NewServer(demo.NewHandler(demo.Balanced))
	url := unavailable.URL
	unavailable.Close()
	p = policyFor(t, dir, sourceFor(t, dir, "unavailable.yaml", url))
	decision = Evaluate(context.Background(), writePolicy(t, dir, p))
	if decision.Status != Error || decision.ExitCode != 1 {
		t.Fatal(decision)
	}
}

func TestReportCannotSubstituteForReviewedScenario(t *testing.T) {
	dir := t.TempDir()
	p := policyFor(t, dir, sourceFor(t, dir, "candidate.yaml", "http://127.0.0.1:1"))
	data, err := os.ReadFile("../../docs/fixtures/inventory.json")
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(dir, "report.json"), data, 0600); err != nil {
		t.Fatal(err)
	}
	digest := sha256.Sum256(data)
	p.Runs[0].Candidate = Source{Path: "report.json", SHA256: hex.EncodeToString(digest[:])}
	if d := Evaluate(context.Background(), writePolicy(t, dir, p)); d.Status != Error || len(d.Runs) != 0 {
		t.Fatal(d)
	}
}
