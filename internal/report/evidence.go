package report

import (
	"time"

	"github.com/orivstelq/faultline/internal/execute"
	"github.com/orivstelq/faultline/internal/scenario"
)

func extendedReason(reason string) bool {
	return reason == "sample_limit" || reason == "settle_timeout" || reason == "numeric_limit"
}

func (r Report) validMetadata() bool {
	e := r.Evidence
	v := r.Verification
	if r.SchemaVersion == 1 {
		for _, a := range v.Assertions {
			if a.PublicID != "" || a.Operator != "" || a.Role != "" {
				return false
			}
		}
		return e == nil
	}
	if e == nil || len(v.Assertions) > 1024 || e.Scenario != "" && !scenario.ValidID(e.Scenario) {
		return false
	}
	seen := map[string]bool{}
	completion := false
	for _, a := range v.Assertions {
		if a.Outcome == "missing" && (a.Operator == "exists" || a.Operator == "absent") {
			return false
		}
		if !scenario.IsOperator(a.Operator) || (a.Role != "invariant" && a.Role != "completion") {
			return false
		}
		completion = completion || a.Role == "completion"
		if a.PublicID != "" {
			if !scenario.ValidID(a.PublicID) || seen[a.PublicID] {
				return false
			}
			seen[a.PublicID] = true
		}
	}
	if v.Reason != "delivery_status_mismatch" && v.Reason != e.StateReason {
		return false
	}
	if e.StateReason == "delivery_status_mismatch" || !validVerificationReason(e.StateReason) && !extendedReason(e.StateReason) {
		return false
	}
	if len(v.Assertions) == 0 && r.Outcome == execute.Completed && e.StateReason != "" {
		return false
	}
	if r.Outcome != execute.Completed || len(v.Assertions) == 0 {
		return e.Attempts == 0 && e.Samples == 0 && e.First == nil && e.Last == nil && !extendedReason(e.StateReason)
	}
	if e.Attempts < 0 || e.Attempts > scenario.MaxProbes || e.Samples < 0 || e.Samples > e.Attempts || e.Attempts-e.Samples > 1 {
		return false
	}
	if !completion && (e.Attempts > 1 || e.StateReason == "sample_limit" || e.StateReason == "settle_timeout") {
		return false
	}
	if e.Attempts == 0 && (v.Status != 0 || v.ReadComplete) {
		return false
	}
	if e.Samples == 0 {
		return e.First == nil && e.Last == nil
	}
	if e.First == nil || e.Last == nil || *e.First < 0 || *e.Last < *e.First || e.Samples == 1 && *e.First != *e.Last || *e.Last-*e.First < time.Duration(e.Samples-1)*10*time.Millisecond {
		return false
	}
	for _, d := range r.Deliveries {
		if d.CompletionOffset > *e.First {
			return false
		}
	}
	return true
}

func (r Report) validState(c Counts, read, skipped, noResponse bool) bool {
	e, v := r.Evidence, r.Verification
	violated, missing, pending := false, false, false
	for _, a := range v.Assertions {
		if a.Role == "completion" {
			pending = pending || a.Outcome != "matched"
			continue
		}
		violated = violated || a.Outcome == "mismatch"
		missing = missing || a.Outcome == "missing"
	}
	reason := e.StateReason
	verdict := execute.Inconclusive
	sample := read && e.Samples > 0 && e.Attempts == e.Samples
	all := c.Assertions.NotEvaluated == 0
	if !all && sample {
		op := v.Assertions[len(v.Assertions)-c.Assertions.NotEvaluated].Operator
		if op != "gt" && op != "gte" && op != "lt" && op != "lte" {
			return false
		}
	}
	switch reason {
	case "":
		if !sample {
			return false
		}
		if violated {
			verdict = execute.Fail
		} else if all && !missing && !pending {
			verdict = execute.Pass
		} else {
			return false
		}
	case "missing_evidence":
		if !sample || !all || !missing || violated {
			return false
		}
	case "numeric_limit":
		if !sample || all || violated {
			return false
		}
	case "sample_limit":
		if !sample || !all || violated || missing || !pending || e.Samples != scenario.MaxProbes {
			return false
		}
	case "overlap_not_observed":
		if !noResponse || !skipped || e.Attempts != 0 || r.Plan.Concurrency < 2 || r.PeakInFlight >= 2 {
			return false
		}
	case "dispatch_window_exceeded":
		if !noResponse || !skipped || e.Attempts != 0 || r.Plan.Concurrency < 2 || r.MaxBatchDispatchSpread <= time.Nanosecond {
			return false
		}
	case "canceled", "request_timeout", "overall_timeout", "settle_timeout":
		if e.Attempts > 0 && e.Attempts == e.Samples && (!sample || !all || !pending || violated || missing) {
			return false
		}
	case "delivery_incomplete":
		return false
	default:
		if !skipped || e.Attempts != e.Samples+1 {
			return false
		}
		if reason == "invalid_json" {
			if !read {
				return false
			}
		} else if reason == "verification_http_status" {
			if !v.ReadComplete || read {
				return false
			}
		} else if v.ReadComplete {
			return false
		}
	}
	if c.StatusMismatches > 0 && reason != "canceled" {
		return v.Verdict == execute.Fail && v.Reason == "delivery_status_mismatch"
	}
	return v.Verdict == verdict && v.Reason == reason
}
