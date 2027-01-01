package gate

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"reflect"
	"slices"

	"github.com/orivstelq/faultline/internal/jsondoc"
	"github.com/orivstelq/faultline/internal/report"
	"github.com/orivstelq/faultline/internal/scenario"
)

const MaxDecisionBytes = 32 * 1024 * 1024

var ErrInvalidDecision = errors.New("invalid gate decision")

// ReadDecision validates a redacted decision for investigation. It cannot
// authenticate its origin or replace a live required gate.
func ReadDecision(ctx context.Context, reader io.Reader) (Decision, error) {
	data, err := io.ReadAll(io.LimitReader(reader, MaxDecisionBytes+1))
	var d Decision
	if len(data) > MaxDecisionBytes {
		return d, report.ErrTooLarge
	}
	if err != nil || json.Unmarshal(data, &d) != nil {
		return d, ErrInvalidDecision
	}
	if d.Version != 1 {
		return d, report.ErrIncompatible
	}
	encoded, err := json.Marshal(d)
	if err != nil {
		return d, ErrInvalidDecision
	}
	var compact bytes.Buffer
	if json.Compact(&compact, data) != nil {
		return d, ErrInvalidDecision
	}
	if !bytes.Equal(encoded, compact.Bytes()) {
		raw, ok := jsondoc.Parse(ctx, data, 16)
		canonical, canonicalOK := jsondoc.Parse(ctx, encoded, 16)
		if !ok || !canonicalOK || !reflect.DeepEqual(raw, canonical) {
			return d, ErrInvalidDecision
		}
	}
	if ctx.Err() != nil || !validDecision(ctx, d) {
		return d, ErrInvalidDecision
	}
	return d, nil
}

func LoadDecision(ctx context.Context, path string) (Decision, error) {
	data, err := readFile(path, MaxDecisionBytes)
	if err != nil {
		return Decision{}, ErrInvalidDecision
	}
	return ReadDecision(ctx, bytes.NewReader(data))
}

func validDecision(ctx context.Context, d Decision) bool {
	if d.Runs == nil || d.Reasons == nil || len(d.Runs) > 32 || len(d.Reasons) > 512 || !slices.Contains([]string{"none", "advisory", "required"}, d.Comparison) {
		return false
	}
	expected := newDecision()
	if len(d.Runs) == 0 {
		if len(d.Reasons) == 0 {
			return false
		}
		for _, reason := range d.Reasons {
			switch reason.Code {
			case "invalid_policy", "invalid_contract_membership":
				if reason.Scenario != "" || reason.Side != "" || reason.Status != Error {
					return false
				}
			case "unreviewed_or_incompatible_contract", "scenario_identity_uncertain":
				status := Error
				if reason.Code == "scenario_identity_uncertain" {
					status = Inconclusive
				}
				if !scenario.ValidID(reason.Scenario) || reason.Side != "candidate" || reason.Status != status {
					return false
				}
			case "canceled":
				if reason != (Reason{Code: "canceled", Status: Canceled}) {
					return false
				}
			default:
				return false
			}
			expected.add(reason.Scenario, reason.Side, reason.Code, reason.Status, true)
		}
		return d.Status == expected.Status && d.ExitCode == expected.ExitCode
	}
	seen := map[string]bool{}
	for _, r := range d.Runs {
		if !scenario.ValidID(r.Scenario) || !scenario.ValidID(r.Revision) || seen[r.Scenario] {
			return false
		}
		seen[r.Scenario] = true
		for _, item := range []*report.Report{r.Candidate, r.Baseline} {
			if item == nil {
				continue
			}
			data, err := json.Marshal(item)
			if err != nil {
				return false
			}
			validated, err := report.Read(ctx, bytes.NewReader(data))
			if err != nil || validated.Evidence == nil || validated.Evidence.Scenario != r.Scenario || validated.Outcome == "planned" {
				return false
			}
			invariant := false
			for _, assertion := range validated.Verification.Assertions {
				if !scenario.ValidID(assertion.PublicID) {
					return false
				}
				invariant = invariant || assertion.Role == "invariant"
			}
			if !invariant {
				return false
			}
		}
		if r.Candidate == nil && slices.Contains(d.Reasons, Reason{r.Scenario, "candidate", "run_canceled", Canceled}) {
			expected.add(r.Scenario, "candidate", "run_canceled", Canceled, true)
		} else {
			count := 0
			if r.Candidate != nil {
				count = r.Candidate.Counts.Planned
			}
			assess(&expected, r.Scenario, "candidate", r.Candidate, count, true)
		}
		change := "none"
		if d.Comparison == "none" {
			if r.Baseline != nil {
				return false
			}
		} else {
			change = "unavailable"
			blocking := d.Comparison == "required"
			if r.Baseline == nil {
				// A nil baseline may also reflect an execution error after validation.
				if slices.Contains(d.Reasons, Reason{r.Scenario, "baseline", "execution_error", Error}) {
					assess(&expected, r.Scenario, "baseline", nil, 0, false)
					expected.add(r.Scenario, "baseline", "comparison_incomplete", Inconclusive, blocking)
				} else {
					expected.add(r.Scenario, "baseline", "comparison_unavailable", Inconclusive, blocking)
				}
			} else {
				count := r.Baseline.Counts.Planned
				assess(&expected, r.Scenario, "baseline", r.Baseline, count, false)
				if complete(r.Baseline, count) && r.Candidate != nil && complete(r.Candidate, r.Candidate.Counts.Planned) {
					change = report.Compare(*r.Baseline, *r.Candidate).Change
					if change == "incompatible" {
						expected.add(r.Scenario, "baseline", "comparison_incompatible", Inconclusive, blocking)
					}
				} else {
					expected.add(r.Scenario, "baseline", "comparison_incomplete", Inconclusive, blocking)
				}
			}
		}
		if change != r.Comparison {
			return false
		}
	}
	if slices.Contains(d.Reasons, Reason{Code: "canceled", Status: Canceled}) {
		expected.add("", "", "canceled", Canceled, true)
	}
	return d.Status == expected.Status && d.ExitCode == expected.ExitCode && reflect.DeepEqual(d.Reasons, expected.Reasons)
}
