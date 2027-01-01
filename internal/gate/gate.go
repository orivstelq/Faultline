// Package gate evaluates a reviewed private policy against fresh local runs.
package gate

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"path/filepath"
	"reflect"
	"slices"

	"github.com/orivstelq/faultline/internal/execute"
	"github.com/orivstelq/faultline/internal/jsondoc"
	"github.com/orivstelq/faultline/internal/localfile"
	"github.com/orivstelq/faultline/internal/report"
	"github.com/orivstelq/faultline/internal/scenario"
)

const (
	Pass           = "PASS"
	Fail           = "FAIL"
	Inconclusive   = "INCONCLUSIVE"
	Error          = "ERROR"
	Canceled       = "CANCELED"
	maxPolicyBytes = 256 * 1024
)

type Source struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
}

type Requirement struct {
	ID       string `json:"id"`
	Role     string `json:"role"`
	Operator string `json:"operator"`
}

type Contract struct {
	ID           string        `json:"id"`
	Revision     string        `json:"revision"`
	Candidate    Source        `json:"candidate"`
	Baseline     *Source       `json:"baseline,omitempty"`
	RequestCount int           `json:"request_count"`
	Assertions   []Requirement `json:"assertions"`
}

type Policy struct {
	Version    int        `json:"version"`
	Comparison string     `json:"comparison"`
	Runs       []Contract `json:"runs"`
}

type Reason struct {
	Scenario string `json:"scenario,omitempty"`
	Side     string `json:"side,omitempty"`
	Code     string `json:"code"`
	Status   string `json:"status"`
}

type Run struct {
	Scenario   string         `json:"scenario"`
	Revision   string         `json:"revision"`
	Candidate  *report.Report `json:"candidate"`
	Baseline   *report.Report `json:"baseline"`
	Comparison string         `json:"comparison"`
}

type Decision struct {
	Version    int      `json:"version"`
	Status     string   `json:"status"`
	ExitCode   int      `json:"exit_code"`
	Comparison string   `json:"comparison"`
	Runs       []Run    `json:"runs"`
	Reasons    []Reason `json:"reasons"`
}

func newDecision() Decision {
	return Decision{Version: 1, Status: Pass, Comparison: "none", Runs: []Run{}, Reasons: []Reason{}}
}

// Business violations take precedence over cancellation, infrastructure errors,
// and incomplete observations. Retain every reason, including advisory ones.
func (d *Decision) add(id, side, code, status string, blocking bool) {
	d.Reasons = append(d.Reasons, Reason{id, side, code, status})
	priority := map[string]int{Pass: 0, Inconclusive: 1, Error: 2, Canceled: 3, Fail: 4}
	if blocking && priority[status] > priority[d.Status] {
		d.Status = status
	}
	d.ExitCode = map[string]int{Pass: 0, Error: 1, Fail: 3, Inconclusive: 4, Canceled: 130}[d.Status]
}

func readFile(path string, limit int64) ([]byte, error) {
	f, err := localfile.Open(path)
	if err != nil {
		return nil, errors.New("file unavailable")
	}
	defer f.Close()
	data, err := io.ReadAll(io.LimitReader(f, limit+1))
	if err != nil || int64(len(data)) > limit {
		return nil, errors.New("invalid file size")
	}
	return data, nil
}

func readPolicy(ctx context.Context, path string) (Policy, bool) {
	var p Policy
	data, err := readFile(path, maxPolicyBytes)
	if err != nil {
		return p, false
	}
	if doc, ok := jsondoc.Parse(ctx, data, 16); !ok || !policyShape(doc) {
		return p, false
	}
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if decoder.Decode(&p) != nil || p.Version != 1 || len(p.Runs) < 1 || len(p.Runs) > 32 {
		return p, false
	}
	return p, p.Comparison == "none" || p.Comparison == "advisory" || p.Comparison == "required"
}

// JSON decoding is case-insensitive for Go struct fields. Check exact keys
// as well as duplicate keys before decoding the private policy.
func object(value any, required []string, optional ...string) (map[string]any, bool) {
	m, ok := value.(map[string]any)
	if !ok {
		return nil, false
	}
	for _, key := range required {
		if m[key] == nil {
			return nil, false
		}
	}
	for key, value := range m {
		if value == nil || !slices.Contains(required, key) && !slices.Contains(optional, key) {
			return nil, false
		}
	}
	return m, true
}

func policyShape(value any) bool {
	p, ok := object(value, []string{"version", "comparison", "runs"})
	if !ok {
		return false
	}
	runs, ok := p["runs"].([]any)
	if !ok {
		return false
	}
	for _, run := range runs {
		c, ok := object(run, []string{"id", "revision", "candidate", "request_count", "assertions"}, "baseline")
		if !ok {
			return false
		}
		if _, ok := object(c["candidate"], []string{"path", "sha256"}); !ok {
			return false
		}
		if c["baseline"] != nil {
			if _, ok := object(c["baseline"], []string{"path", "sha256"}); !ok {
				return false
			}
		}
		assertions, ok := c["assertions"].([]any)
		if !ok {
			return false
		}
		for _, assertion := range assertions {
			if _, ok := object(assertion, []string{"id", "role", "operator"}); !ok {
				return false
			}
		}
	}
	return true
}

func loadSource(dir string, source Source) (scenario.Scenario, string) {
	if source.Path == "" || len(source.SHA256) != 64 {
		return scenario.Scenario{}, "invalid_source"
	}
	if decoded, err := hex.DecodeString(source.SHA256); err != nil || hex.EncodeToString(decoded) != source.SHA256 {
		return scenario.Scenario{}, "invalid_source"
	}
	path := source.Path
	if !filepath.IsAbs(path) {
		path = filepath.Join(dir, path)
	}
	data, err := readFile(path, scenario.MaxBytes)
	if err != nil {
		return scenario.Scenario{}, "invalid_source"
	}
	digest := sha256.Sum256(data)
	if hex.EncodeToString(digest[:]) != source.SHA256 {
		return scenario.Scenario{}, "scenario_identity_uncertain"
	}
	s, err := scenario.Parse(bytes.NewReader(data))
	if err != nil {
		return scenario.Scenario{}, "invalid_source"
	}
	return s, ""
}

func matches(c Contract, s scenario.Scenario) bool {
	if s.PublicScenario == nil || string(*s.PublicScenario) != c.ID || int(s.Execution.RequestCount) != c.RequestCount ||
		len(s.Request.ExpectedStatuses) == 0 || s.Verification == nil || len(c.Assertions) != len(s.StateAssertions) || len(c.Assertions) == 0 {
		return false
	}
	required := map[string]Requirement{}
	for _, a := range c.Assertions {
		if !scenario.ValidID(a.ID) || required[a.ID].ID != "" {
			return false
		}
		required[a.ID] = a
	}
	invariant := false
	for _, a := range s.StateAssertions {
		role := "invariant"
		if a.Completion {
			role = "completion"
		} else {
			invariant = true
		}
		if expected := required[a.PublicID]; expected.ID == "" || expected.Operator != a.Op() || expected.Role != role {
			return false
		}
	}
	return invariant
}

type prepared struct {
	contract   Contract
	candidate  scenario.Scenario
	baseline   *scenario.Scenario
	compatible bool
}

// Evaluate loads and validates all contracts before dispatch. It executes the
// exact bytes whose private digest was reviewed, without importing past reports.
func Evaluate(ctx context.Context, policyPath string) Decision {
	d := newDecision()
	p, valid := readPolicy(ctx, policyPath)
	if ctx.Err() != nil {
		d.add("", "", "canceled", Canceled, true)
		return d
	}
	if !valid {
		d.add("", "", "invalid_policy", Error, true)
		return d
	}
	d.Comparison = p.Comparison
	seen := map[string]bool{}
	preparedRuns := []prepared{}
	for _, c := range p.Runs {
		if !scenario.ValidID(c.ID) || !scenario.ValidID(c.Revision) || seen[c.ID] || p.Comparison == "none" && c.Baseline != nil {
			d.add("", "", "invalid_contract_membership", Error, true)
			continue
		}
		seen[c.ID] = true
		s, reason := loadSource(filepath.Dir(policyPath), c.Candidate)
		if reason == "scenario_identity_uncertain" {
			d.add(c.ID, "candidate", reason, Inconclusive, true)
			continue
		}
		if reason != "" || !matches(c, s) {
			d.add(c.ID, "candidate", "unreviewed_or_incompatible_contract", Error, true)
			continue
		}
		pr := prepared{contract: c, candidate: s}
		if c.Baseline != nil {
			b, reason := loadSource(filepath.Dir(policyPath), *c.Baseline)
			if reason == "" && matches(c, b) && b.Target != s.Target {
				comparable := b
				comparable.Target = s.Target
				pr.compatible = reflect.DeepEqual(comparable, s)
				if pr.compatible {
					pr.baseline = &b
				}
			}
		}
		preparedRuns = append(preparedRuns, pr)
	}
	if d.Status != Pass {
		return d
	}
	for _, pr := range preparedRuns {
		c := pr.contract
		r := Run{Scenario: c.ID, Revision: c.Revision, Comparison: "none"}
		if ctx.Err() != nil {
			d.add(c.ID, "candidate", "run_canceled", Canceled, true)
		} else {
			r.Candidate = run(ctx, pr.candidate)
			assess(&d, c.ID, "candidate", r.Candidate, c.RequestCount, true)
		}
		if p.Comparison != "none" {
			r.Comparison = "unavailable"
			if !pr.compatible || ctx.Err() != nil {
				d.add(c.ID, "baseline", "comparison_unavailable", Inconclusive, p.Comparison == "required")
			} else {
				r.Baseline = run(ctx, *pr.baseline)
				assess(&d, c.ID, "baseline", r.Baseline, c.RequestCount, false)
				if complete(r.Baseline, c.RequestCount) && complete(r.Candidate, c.RequestCount) {
					r.Comparison = report.Compare(*r.Baseline, *r.Candidate).Change
					if r.Comparison == "incompatible" {
						d.add(c.ID, "baseline", "comparison_incompatible", Inconclusive, p.Comparison == "required")
					}
				} else {
					d.add(c.ID, "baseline", "comparison_incomplete", Inconclusive, p.Comparison == "required")
				}
			}
		}
		d.Runs = append(d.Runs, r)
	}
	if ctx.Err() != nil {
		d.add("", "", "canceled", Canceled, true)
	}
	return d
}

func run(ctx context.Context, s scenario.Scenario) *report.Report {
	result, err := execute.Run(ctx, s)
	if err != nil {
		return nil
	}
	r := report.New(s, result)
	return &r
}

func complete(r *report.Report, count int) bool {
	if r == nil || r.Evidence == nil || r.Evidence.Samples == 0 || r.Counts.Planned != count || r.Counts.Attempted != count || r.Counts.ReadsCompleted != count || report.Describe(*r).Completeness != "complete" {
		return false
	}
	for _, a := range r.Verification.Assertions {
		if a.Role == "completion" && a.Outcome != "matched" {
			return false
		}
	}
	return true
}

func assess(d *Decision, id, side string, r *report.Report, count int, blocking bool) {
	add := func(code, status string) { d.add(id, side, code, status, blocking) }
	if r == nil {
		add("execution_error", Error)
		return
	}
	if r.Counts.StatusMismatches > 0 {
		add("delivery_status_mismatch", Fail)
	}
	for _, a := range r.Verification.Assertions {
		if a.Role == "invariant" && a.Outcome == "mismatch" {
			add("invariant_mismatch", Fail)
			break
		}
	}
	if r.Outcome == execute.Canceled || r.Verification.Reason == "canceled" {
		add("run_canceled", Canceled)
	}
	if !complete(r, count) {
		switch r.Reason {
		case "connection_refused", "destination_rejected", "tls_verification", "connection_failed", "connection_unreachable", "invalid_request", "redirect_rejected", "response_body_limit", "response_header_limit", "protocol_upgrade_rejected":
			add("delivery_infrastructure_error", Error)
		}
		stateReason := r.Verification.Reason
		if r.Evidence != nil {
			stateReason = r.Evidence.StateReason
		}
		switch stateReason {
		case "connection_refused", "destination_rejected", "tls_verification", "connection_failed", "connection_unreachable", "invalid_request", "invalid_json", "verification_http_status", "redirect_rejected", "response_body_limit", "response_header_limit", "protocol_upgrade_rejected":
			add("verification_error", Error)
		}
		add("required_evidence_incomplete", Inconclusive)
	} else if r.Verification.Verdict != execute.Pass && r.Verification.Verdict != execute.Fail {
		add("required_evidence_incomplete", Inconclusive)
	}
}
