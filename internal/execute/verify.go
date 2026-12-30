package execute

import (
	"bytes"
	"context"
	"net/http"
	"net/url"
	"time"

	"github.com/orivstelq/faultline/internal/scenario"
)

type Verdict string

const (
	Pass         Verdict = "PASS"
	Fail         Verdict = "FAIL"
	Inconclusive Verdict = "INCONCLUSIVE"
	NotEvaluated Verdict = "NOT_EVALUATED"
)

type VerificationResult struct {
	StateReason       string
	Attempts, Samples int
	First, Last       time.Duration
	Verdict           Verdict
	Reason            string
	Response
	Assertions []AssertionOutcome
}

type AssertionOutcome string

const (
	Matched  AssertionOutcome = "matched"
	Mismatch AssertionOutcome = "mismatch"
	Missing  AssertionOutcome = "missing"
)

type AssertionCounts struct {
	Matched      int `json:"matched"`
	Mismatched   int `json:"mismatch"`
	Missing      int `json:"missing"`
	NotEvaluated int `json:"not_evaluated"`
}

func (v VerificationResult) Counts() (counts AssertionCounts) {
	for _, outcome := range v.Assertions {
		switch outcome {
		case Matched:
			counts.Matched++
		case Mismatch:
			counts.Mismatched++
		case Missing:
			counts.Missing++
		default:
			counts.NotEvaluated++
		}
	}
	return counts
}

func verify(parent, runCtx context.Context, transport *http.Transport, origin url.URL, s scenario.Scenario, start time.Time) VerificationResult {
	window := runCtx
	var interval time.Duration
	if policy := s.Verification.Settle; policy != nil {
		var cancel context.CancelFunc
		window, cancel = context.WithTimeout(runCtx, time.Duration(policy.Deadline))
		defer cancel()
		interval = time.Duration(policy.Interval)
	}
	return observe(parent, runCtx, window, start, interval, len(s.StateAssertions), func() VerificationResult {
		return sample(parent, runCtx, window, transport, origin, s)
	})
}

// A pending completion can justify another GET. Errors and invariant
// violations are terminal, so a later sample cannot erase them.
func observe(parent, runCtx, window context.Context, start time.Time, interval time.Duration, n int, probe func() VerificationResult) VerificationResult {
	v := VerificationResult{Verdict: Inconclusive, Assertions: make([]AssertionOutcome, n)}
	for {
		if v.Attempts > 0 {
			wait(window, interval)
		}
		if reason := windowReason(parent, runCtx, window); reason != "" {
			v.Reason = reason
			return v
		}
		next := probe()
		next.Attempts += v.Attempts
		next.Samples, next.First, next.Last = v.Samples, v.First, v.Last
		if next.Verdict == Pass || next.Verdict == Fail || next.Reason == "pending" || next.Reason == "missing_evidence" || next.Reason == "numeric_limit" {
			next.Samples++
			next.Last = time.Since(start)
			if next.Samples == 1 {
				next.First = next.Last
			}
		}
		v = next
		if v.Reason != "pending" {
			return v
		}
		if v.Attempts >= scenario.MaxProbes {
			v.Reason = "sample_limit"
			return v
		}
	}
}

func windowReason(parent, runCtx, window context.Context) string {
	if parent.Err() == context.Canceled {
		return "canceled"
	}
	now := time.Now()
	if runCtx.Err() != nil || deadlineReached(runCtx, now) {
		return "overall_timeout"
	}
	if window.Err() != nil || deadlineReached(window, now) {
		return "settle_timeout"
	}
	return ""
}

func sample(parent, runCtx, window context.Context, transport *http.Transport, origin url.URL, s scenario.Scenario) VerificationResult {
	ctx, cancel := context.WithTimeout(window, time.Duration(s.Execution.Limits.RequestTimeout))
	defer cancel()

	result := VerificationResult{Verdict: Inconclusive, Assertions: make([]AssertionOutcome, len(s.StateAssertions))}
	if reason := sampleTimeout(parent, runCtx, window, ctx); reason != "" {
		result.Verdict, result.Reason = Inconclusive, reason
		return result
	}

	result.Attempts = 1
	settings := s.Verification
	var evidence bytes.Buffer
	result.Response, result.Reason = exchange(ctx, transport, http.MethodGet,
		sameOriginURL(origin, string(settings.Path)), configuredHeaders(settings.Headers), "",
		int64(s.Execution.Limits.MaxResponseBytes), &evidence)
	if reason := sampleTimeout(parent, runCtx, window, ctx); reason != "" {
		result.Reason = reason
	}
	if result.Reason != "" {
		return result
	}
	if result.Status < 200 || result.Status >= 300 {
		result.Reason = "verification_http_status"
		return result
	}

	document, valid := parseEvidence(ctx, evidence.Bytes())
	if valid {
		evaluate(ctx, document, s, &result)
	}
	if reason := sampleTimeout(parent, runCtx, window, ctx); reason != "" {
		result.Verdict, result.Reason = Inconclusive, reason
		return result
	}
	if !valid {
		result.Reason = "invalid_json"
	}
	return result
}

func sampleTimeout(parent, runCtx, window, request context.Context) string {
	if reason := windowReason(parent, runCtx, window); reason != "" {
		return reason
	}
	if request.Err() != nil || deadlineReached(request, time.Now()) {
		return "request_timeout"
	}
	return ""
}

func verificationTimeout(parent, runCtx, requestCtx context.Context) string {
	switch {
	case parent.Err() == context.Canceled:
		return "canceled"
	case runCtx.Err() != nil:
		return "overall_timeout"
	case requestCtx.Err() != nil:
		return "request_timeout"
	default:
		return ""
	}
}
