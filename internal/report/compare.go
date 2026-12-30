package report

import (
	"reflect"
	"time"

	"github.com/orivstelq/faultline/internal/execute"
)

// Overview deliberately excludes paths, filenames and unconstrained build strings.
type Overview struct {
	Schema       int             `json:"schema"`
	Scenario     string          `json:"scenario,omitempty"`
	Execution    execute.Outcome `json:"execution"`
	Verdict      execute.Verdict `json:"verdict"`
	Completeness string          `json:"completeness"`
	Reason       string          `json:"reason"`
	Counts       Counts          `json:"counts"`
	Evidence     *Evidence       `json:"evidence,omitempty"`
	LastDelivery *time.Duration  `json:"last_delivery_ns"`
}

func Describe(r Report) Overview {
	v := r.Verification
	o := Overview{Schema: r.SchemaVersion, Execution: r.Outcome, Verdict: v.Verdict, Reason: v.Reason, Counts: r.Counts, Evidence: r.Evidence, Completeness: "complete"}
	if r.Evidence != nil {
		o.Scenario = r.Evidence.Scenario
	}
	var last time.Duration
	for _, d := range r.Deliveries {
		if d.Attempted {
			last = max(last, d.CompletionOffset)
			o.LastDelivery = &last
		}
	}
	switch {
	case r.Outcome == "planned":
		o.Completeness = "not_evaluated"
	case r.Outcome != execute.Completed || v.Verdict == execute.Inconclusive || r.Counts.Assertions.Missing+r.Counts.Assertions.NotEvaluated > 0:
		o.Completeness = "incomplete"
	case v.Verdict == execute.NotEvaluated:
		o.Completeness = "not_evaluated"
	case r.Evidence != nil && r.Evidence.StateReason != "":
		o.Completeness = "incomplete"
	case r.Evidence == nil && v.Reason == "delivery_status_mismatch" && len(v.Assertions) > 0:
		o.Completeness = "unknown"
	}
	return o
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

// Compare accepts validated reports. Numeric declaration positions never
// establish identity. Even matching IDs are user claims.
func Compare(a, b Report) Comparison {
	d := Comparison{Version: 1, Base: Describe(a), Candidate: Describe(b), ScheduleEqual: reflect.DeepEqual(a.Plan, b.Plan), Warnings: []string{}, Assertions: []Correspondence{}}
	x, y := d.Base, d.Candidate
	incompatible := false
	warn := func(message string) { d.Warnings = append(d.Warnings, message) }
	if x.Schema != y.Schema {
		warn("Different report versions. Legacy sample counts are unknown.")
	}
	if !d.ScheduleEqual {
		warn("Schedules differ.")
		incompatible = true
	}
	conflict := x.Scenario != "" && y.Scenario != "" && x.Scenario != y.Scenario
	if conflict {
		warn("Public scenario IDs differ.")
		incompatible = true
	}
	if x.Scenario == "" || y.Scenario == "" {
		warn("Scenario identity unavailable.")
	}
	if (x.Execution == planned) != (y.Execution == planned) {
		warn("A plan is not a run.")
		incompatible = true
	}
	ids := map[string]*Assertion{}
	for i := range b.Verification.Assertions {
		item := &b.Verification.Assertions[i]
		if item.PublicID != "" && !conflict {
			ids[item.PublicID] = item
		}
	}
	uncertain, changed := false, false
	add := func(left, right *Assertion) {
		match := "public_id"
		switch {
		case left == nil || right == nil:
			match = "unmatched"
			if left != nil && left.PublicID == "" || right != nil && right.PublicID == "" {
				match = "uncertain"
			}
			uncertain = true
		case left.Operator != right.Operator || left.Role != right.Role:
			match = "incompatible"
			incompatible = true
		case left.Outcome != right.Outcome:
			changed = true
		}
		d.Assertions = append(d.Assertions, Correspondence{match, left, right})
	}
	for i := range a.Verification.Assertions {
		left := &a.Verification.Assertions[i]
		add(left, ids[left.PublicID])
		delete(ids, left.PublicID)
	}
	for i := range b.Verification.Assertions {
		right := &b.Verification.Assertions[i]
		if conflict || right.PublicID == "" || ids[right.PublicID] != nil {
			add(nil, right)
		}
	}
	if uncertain {
		warn("Some assertions lack a counterpart or explicit ID. Positions are not matched.")
	}
	if incompatible {
		d.Change = "incompatible"
		return d
	}
	d.Change = "unchanged"
	if changed || x.Schema != y.Schema || x.Execution != y.Execution || x.Verdict != y.Verdict || x.Reason != y.Reason || x.Counts != y.Counts || x.Completeness != y.Completeness || x.Scenario != y.Scenario || uncertain || differentSamples(a.Evidence, b.Evidence) {
		d.Change = "changed_evidence"
	}
	if !uncertain && x.Scenario != "" && x.Scenario == y.Scenario && x.Execution == execute.Completed && y.Execution == execute.Completed {
		if x.Verdict == execute.Fail && y.Verdict == execute.Pass {
			d.Change = "observed_improvement"
		}
		if x.Verdict == execute.Pass && y.Verdict == execute.Fail {
			d.Change = "observed_degradation"
		}
	}
	return d
}

func differentSamples(a, b *Evidence) bool {
	if a == nil || b == nil {
		return a != b
	}
	return a.Samples != b.Samples || a.Attempts != b.Attempts || a.StateReason != b.StateReason
}

type Summary struct {
	Version      int             `json:"version"`
	Verdict      execute.Verdict `json:"verdict"`
	Reports      []Overview      `json:"reports"`
	Failed       int             `json:"failed"`
	Incomplete   int             `json:"incomplete"`
	NotEvaluated int             `json:"not_evaluated"`
	Incompatible []int           `json:"incompatible"`
}

// Summarize preserves argument order. An incompatible version is represented
// only by its one-based argument index, with no invented report data.
func Summarize(items []Overview, incompatible []int) Summary {
	s := Summary{Version: 1, Reports: items, Incompatible: incompatible, Verdict: execute.NotEvaluated}
	for _, o := range items {
		if o.Completeness == "incomplete" || o.Completeness == "unknown" {
			s.Incomplete++
		}
		switch o.Verdict {
		case execute.Fail:
			s.Failed++
		case execute.Pass:
			s.Verdict = execute.Pass
		case execute.NotEvaluated:
			s.NotEvaluated++
		}
	}
	if s.Incomplete+len(incompatible) > 0 || s.NotEvaluated > 0 && s.Verdict == execute.Pass {
		s.Verdict = execute.Inconclusive
	}
	if s.Failed > 0 {
		s.Verdict = execute.Fail
	}
	return s
}
