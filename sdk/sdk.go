// Package sdk embeds Faultline's bounded local planning, execution and report
// validation. Its Go API is experimental during the 0.x release series.
package sdk

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"time"

	"github.com/orivstelq/faultline/internal/execute"
	"github.com/orivstelq/faultline/internal/gate"
	"github.com/orivstelq/faultline/internal/report"
	"github.com/orivstelq/faultline/internal/scenario"
)

// Error exposes a closed classification without private paths or input values.
type Error struct {
	Code  string
	cause error
}

func (e *Error) Error() string  { return "faultline: " + e.Code }
func (e *Error) Unwrap() error  { return e.cause }
func failure(code string) error { return &Error{Code: code} }
func contextError(ctx context.Context) error {
	if ctx == nil {
		return failure("invalid_context")
	}
	if err := ctx.Err(); err != nil {
		return &Error{Code: "canceled", cause: err}
	}
	return nil
}

// Verdict is the engine's state verification verdict.
type Verdict string

const (
	Pass         Verdict = "PASS"
	Fail         Verdict = "FAIL"
	Inconclusive Verdict = "INCONCLUSIVE"
	NotEvaluated Verdict = "NOT_EVALUATED"
	Invalid      Verdict = "INVALID"
)

// Scenario is an opaque, validated immutable scenario. The zero value is invalid.
// Parsing uses the same bounded strict YAML v1 parser as the CLI.
type Scenario struct {
	value scenario.Scenario
	valid bool
}

func ParseScenario(reader io.Reader) (Scenario, error) {
	if reader == nil {
		return Scenario{}, failure("invalid_scenario")
	}
	s, err := scenario.Parse(reader)
	if err != nil {
		return Scenario{}, failure("invalid_scenario")
	}
	return Scenario{s, true}, nil
}

// Report is an immutable validated report. Its JSON representation is exactly
// the CLI report schema v1 or v2. A zero value cannot be serialized or pass.
type Report struct {
	value report.Report
	valid bool
}

func Plan(s Scenario) (Report, error) {
	if !s.valid {
		return Report{}, failure("invalid_scenario")
	}
	p, err := execute.BuildPlan(s.value)
	if err != nil {
		return Report{}, failure("invalid_scenario")
	}
	return Report{report.Planned(s.value, p), true}, nil
}

// Run returns the report even for an observed failure, incomplete run or
// cancellation during execution. Check ExitCode or Verdict, independently of
// the returned error. Errors indicate input/setup failure before a report.
func Run(ctx context.Context, s Scenario) (Report, error) {
	if err := contextError(ctx); err != nil {
		return Report{}, err
	}
	if !s.valid {
		return Report{}, failure("invalid_scenario")
	}
	r, err := execute.Run(ctx, s.value)
	if err != nil {
		return Report{}, failure("execution_error")
	}
	return Report{report.New(s.value, r), true}, nil
}
func ReadReport(ctx context.Context, reader io.Reader) (Report, error) {
	if err := contextError(ctx); err != nil {
		return Report{}, err
	}
	if reader == nil {
		return Report{}, failure("invalid_report")
	}
	r, err := report.Read(ctx, reader)
	if err != nil {
		if e := contextError(ctx); e != nil {
			return Report{}, e
		}
		if errors.Is(err, report.ErrIncompatible) {
			return Report{}, failure("unsupported_report_version")
		}
		if errors.Is(err, report.ErrTooLarge) {
			return Report{}, failure("report_too_large")
		}
		return Report{}, failure("invalid_report")
	}
	return Report{r, true}, nil
}
func (r Report) MarshalJSON() ([]byte, error) {
	if !r.valid {
		return nil, failure("invalid_report")
	}
	return json.Marshal(r.value)
}
func (r *Report) UnmarshalJSON(data []byte) error {
	v, err := ReadReport(context.Background(), bytes.NewReader(data))
	if err != nil {
		return err
	}
	*r = v
	return nil
}
func (r Report) ExitCode() int {
	if !r.valid {
		return 1
	}
	return r.value.ExitCode
}
func (r Report) Verdict() Verdict {
	if !r.valid {
		return Invalid
	}
	return Verdict(r.value.Verification.Verdict)
}
func (r Report) ExecutionReason() string {
	if !r.valid {
		return "invalid_report"
	}
	return r.value.Reason
}

type AssertionCounts struct {
	Matched      int `json:"matched"`
	Mismatched   int `json:"mismatch"`
	Missing      int `json:"missing"`
	NotEvaluated int `json:"not_evaluated"`
}
type Counts struct {
	Planned          int             `json:"planned"`
	Attempted        int             `json:"attempted"`
	HeadersReceived  int             `json:"headers_received"`
	ReadsCompleted   int             `json:"reads_completed"`
	StatusMismatches int             `json:"status_mismatches"`
	Assertions       AssertionCounts `json:"assertions"`
}
type Assertion struct {
	PublicID string `json:"public_id,omitempty"`
	Operator string `json:"operator,omitempty"`
	Role     string `json:"role,omitempty"`
	ID       int    `json:"id"`
	Outcome  string `json:"outcome"`
}

func (r Report) Assertions() []Assertion {
	if !r.valid {
		return nil
	}
	out := make([]Assertion, len(r.value.Verification.Assertions))
	for i, a := range r.value.Verification.Assertions {
		out[i] = Assertion(a)
	}
	return out
}

type Evidence struct {
	Scenario    string         `json:"public_scenario,omitempty"`
	Attempts    int            `json:"attempts"`
	Samples     int            `json:"samples"`
	First       *time.Duration `json:"first_sample_ns"`
	Last        *time.Duration `json:"last_sample_ns"`
	StateReason string         `json:"state_reason"`
}
type Overview struct {
	Schema       int            `json:"schema"`
	Scenario     string         `json:"scenario,omitempty"`
	Execution    string         `json:"execution"`
	Verdict      Verdict        `json:"verdict"`
	Completeness string         `json:"completeness"`
	Reason       string         `json:"reason"`
	Counts       Counts         `json:"counts"`
	Evidence     *Evidence      `json:"evidence,omitempty"`
	LastDelivery *time.Duration `json:"last_delivery_ns"`
}

func durationCopy(p *time.Duration) *time.Duration {
	if p == nil {
		return nil
	}
	copy := *p
	return &copy
}
func overview(o report.Overview) Overview {
	c := o.Counts
	v := Overview{Schema: o.Schema, Scenario: o.Scenario, Execution: string(o.Execution), Verdict: Verdict(o.Verdict), Completeness: o.Completeness, Reason: o.Reason, Counts: Counts{Planned: c.Planned, Attempted: c.Attempted, HeadersReceived: c.HeadersReceived, ReadsCompleted: c.ReadsCompleted, StatusMismatches: c.StatusMismatches, Assertions: AssertionCounts(c.Assertions)}, LastDelivery: durationCopy(o.LastDelivery)}
	if e := o.Evidence; e != nil {
		v.Evidence = &Evidence{e.Scenario, e.Attempts, e.Samples, durationCopy(e.First), durationCopy(e.Last), e.StateReason}
	}
	return v
}
func (r Report) Overview() Overview {
	if !r.valid {
		return Overview{Verdict: Invalid, Execution: "invalid", Completeness: "unknown", Reason: "invalid_report"}
	}
	return overview(report.Describe(r.value))
}

type Correspondence struct {
	Match     string     `json:"match"`
	Base      *Assertion `json:"base"`
	Candidate *Assertion `json:"candidate"`
}
type Comparison struct {
	Version       int              `json:"version"`
	Base          Overview         `json:"base"`
	Candidate     Overview         `json:"candidate"`
	ScheduleEqual bool             `json:"schedule_equal"`
	Change        string           `json:"change"`
	Warnings      []string         `json:"warnings"`
	Assertions    []Correspondence `json:"assertions"`
}

func Compare(a, b Report) (Comparison, error) {
	if !a.valid || !b.valid {
		return Comparison{}, failure("invalid_report")
	}
	d := report.Compare(a.value, b.value)
	out := Comparison{Version: d.Version, Base: overview(d.Base), Candidate: overview(d.Candidate), ScheduleEqual: d.ScheduleEqual, Change: d.Change, Warnings: append([]string{}, d.Warnings...), Assertions: make([]Correspondence, len(d.Assertions))}
	for i, row := range d.Assertions {
		out.Assertions[i].Match = row.Match
		if row.Base != nil {
			v := Assertion(*row.Base)
			out.Assertions[i].Base = &v
		}
		if row.Candidate != nil {
			v := Assertion(*row.Candidate)
			out.Assertions[i].Candidate = &v
		}
	}
	return out, nil
}

// Decision wraps the separate policy decision v1. Imported decisions never
// substitute for a fresh invocation of EvaluateGate.
type Decision struct {
	value gate.Decision
	valid bool
}
type Reason struct {
	Scenario string `json:"scenario,omitempty"`
	Side     string `json:"side,omitempty"`
	Code     string `json:"code"`
	Status   string `json:"status"`
}
type GateRun struct {
	Scenario, Revision, Comparison string
	Candidate, Baseline            *Report
}

func EvaluateGate(ctx context.Context, policyPath string) (Decision, error) {
	if err := contextError(ctx); err != nil {
		return Decision{}, err
	}
	return Decision{gate.Evaluate(ctx, policyPath), true}, nil
}
func ReadDecision(ctx context.Context, reader io.Reader) (Decision, error) {
	if err := contextError(ctx); err != nil {
		return Decision{}, err
	}
	if reader == nil {
		return Decision{}, failure("invalid_decision")
	}
	d, err := gate.ReadDecision(ctx, reader)
	if err != nil {
		if e := contextError(ctx); e != nil {
			return Decision{}, e
		}
		if errors.Is(err, report.ErrIncompatible) {
			return Decision{}, failure("unsupported_decision_version")
		}
		if errors.Is(err, report.ErrTooLarge) {
			return Decision{}, failure("decision_too_large")
		}
		return Decision{}, failure("invalid_decision")
	}
	return Decision{d, true}, nil
}
func (d Decision) Status() string {
	if !d.valid {
		return "ERROR"
	}
	return d.value.Status
}
func (d Decision) ExitCode() int {
	if !d.valid {
		return 1
	}
	return d.value.ExitCode
}
func (d Decision) Reasons() []Reason {
	if !d.valid {
		return nil
	}
	out := make([]Reason, len(d.value.Reasons))
	for i, r := range d.value.Reasons {
		out[i] = Reason(r)
	}
	return out
}
func (d Decision) Runs() []GateRun {
	if !d.valid {
		return nil
	}
	out := make([]GateRun, len(d.value.Runs))
	for i, r := range d.value.Runs {
		item := GateRun{Scenario: r.Scenario, Revision: r.Revision, Comparison: r.Comparison}
		if r.Candidate != nil {
			item.Candidate = &Report{*r.Candidate, true}
		}
		if r.Baseline != nil {
			item.Baseline = &Report{*r.Baseline, true}
		}
		out[i] = item
	}
	return out
}
func (d Decision) MarshalJSON() ([]byte, error) {
	if !d.valid {
		return nil, failure("invalid_decision")
	}
	return json.Marshal(d.value)
}
