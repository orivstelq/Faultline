package execute

import (
	"context"
	"fmt"
	"github.com/orivstelq/faultline/internal/scenario"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
	"testing/synctest"
	"time"
)

func TestOperators(t *testing.T) {
	for _, tc := range []struct {
		op, doc string
		out     AssertionOutcome
	}{
		{"not_equals: 1", "2", Matched}, {"not_equals: 1", "1.0", Mismatch}, {"not_equals: 1", "\"2\"", Mismatch},
		{"gt: 9007199254740992", "9007199254740993", Matched}, {"gte: 1e-3", "0.001", Matched}, {"lte: -1", "-2", Matched}, {"lt: 0", "-0", Mismatch}, {"lt: 5", "true", Mismatch}, {"lt: 1", "1e129", ""},
		{"length: 0", "[]", Matched}, {"length: 1", "[null]", Matched}, {"length: 1", "\"a\"", Mismatch},
		{"exists: true", "null", Matched}, {"absent: true", "null", Mismatch},
	} {
		s := verificationScenario(t, "http://127.0.0.1", "  - {path: '', "+tc.op+"}\n")
		doc, ok := parseEvidence(t.Context(), []byte(tc.doc))
		if !ok || compare(s.StateAssertions[0], doc, true) != tc.out {
			t.Error(tc)
		}
	}
	if compare(scenario.StateAssertion{Operator: "absent"}, nil, false) != Matched {
		t.Fatal("missing")
	}
	for _, op := range []string{"exists: false", "absent: 1", "gt: '1'", "lte: 1e129", "length: 1.0", "length: -1", "gt: 1, lt: 2", "equals: 1, public_id: 'a b'", "equals: 1, role: completion", "equals: 1, public_id: x}\n  - {path: /other, equals: 2, public_id: x"} {
		if _, err := scenario.Parse(strings.NewReader(fmt.Sprintf(scenarioYAML, "http://127.0.0.1") + verificationConfig + "  - {path: /x, " + op + "}\n")); err == nil {
			t.Error(op)
		}
	}
}

func TestSettling(t *testing.T) {
	for _, bad := range []bool{false, true} {
		var posts, gets atomic.Int32
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method == "POST" {
				posts.Add(1)
				return
			}
			x := 1
			if bad {
				x = -1
			}
			fmt.Fprintf(w, `{"count":%d,"done":%t}`, x, gets.Add(1) > 1)
		}))
		s := verificationScenario(t, server.URL, `  - {path: /count, gte: 0, public_id: stock}
  - {path: /count, lt: 3}
  - {path: /done, equals: true, role: completion}
`, "verification:\n", "verification:\n  settle: {interval: 10ms, deadline: 500ms}\n")
		v := run(t, t.Context(), s).Verification
		server.Close()
		if posts.Load() != 2 || int(gets.Load()) != v.Samples || v.Samples != v.Attempts || v.Last < v.First || bad && (v.Verdict != Fail || v.Samples != 1) || !bad && (v.Verdict != Pass || v.Samples != 2) {
			t.Fatal(v)
		}
	}
}

func TestObservationBudget(t *testing.T) {
	for _, reason := range []string{"canceled", "settle_timeout", "overall_timeout", "sample_limit"} {
		t.Run(reason, func(t *testing.T) {
			synctest.Test(t, func(t *testing.T) {
				parent, stop := context.WithCancel(t.Context())
				defer stop()
				budget := time.Second
				if reason == "overall_timeout" {
					budget = 15 * time.Millisecond
				}
				ctx, cancel := context.WithTimeout(parent, budget)
				defer cancel()
				windowDuration := time.Second
				if reason == "settle_timeout" {
					windowDuration = 15 * time.Millisecond
				}
				window, finish := context.WithTimeout(ctx, windowDuration)
				defer finish()
				if reason == "canceled" {
					time.AfterFunc(15*time.Millisecond, stop)
				}
				v := observe(parent, ctx, window, time.Now(), 10*time.Millisecond, 1, func() VerificationResult {
					return VerificationResult{Attempts: 1, Verdict: Inconclusive, Reason: "pending"}
				})
				want := 2
				if reason == "sample_limit" {
					want = scenario.MaxProbes
				}
				if v.Reason != reason || v.Samples != want || v.Verdict != Inconclusive {
					t.Error(v)
				}
			})
		})
	}
}
