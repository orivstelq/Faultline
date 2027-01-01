// Package reduce minimizes failures of the bundled, owned synthetic fixtures.
package reduce

import (
	"bytes"
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"runtime"
	"slices"
	"sync"
	"time"

	"github.com/orivstelq/faultline/internal/demo"
	"github.com/orivstelq/faultline/internal/execute"
	"github.com/orivstelq/faultline/internal/report"
	"github.com/orivstelq/faultline/internal/scenario"
)

const (
	Matched   = "matched_failure"
	Passed    = "pass"
	Other     = "other_failure"
	Uncertain = "inconclusive"
	Error     = "error"
)

type Options struct {
	Fixture          string
	Seed             uint64
	Trials, Requests int
	Timeout          time.Duration
}
type Membership struct {
	Deliveries []string `json:"deliveries"`
	Jitter     bool     `json:"jitter"`
}
type Predicate struct {
	Assertion  string `json:"assertion"`
	Class      string `json:"class"`
	Identity   string `json:"identity"`
	Completion string `json:"completion"`
}
type Attempt struct {
	Membership Membership `json:"membership"`
	Outcome    string     `json:"outcome"`
}
type Frequency struct {
	Matched  int `json:"matched"`
	Attempts int `json:"attempts"`
}
type Result struct {
	Version           int            `json:"version"`
	Fixture           string         `json:"fixture"`
	PlannerVersion    int            `json:"planner_version"`
	Seed              string         `json:"seed"`
	Predicate         Predicate      `json:"predicate"`
	Original          Membership     `json:"original"`
	Reduced           *Membership    `json:"reduced"`
	OriginalReport    *report.Report `json:"original_report"`
	ReducedReport     *report.Report `json:"reduced_report"`
	OriginalFrequency Frequency      `json:"original_frequency"`
	ReducedFrequency  Frequency      `json:"reduced_frequency"`
	Attempts          []Attempt      `json:"attempts"`
	Totals            map[string]int `json:"totals"`
	Requests          int            `json:"requests"`
	OneMinimal        bool           `json:"one_minimal"`
	Status            string         `json:"status"`
	Stop              string         `json:"stop"`
}

// Each trial owns a new loopback server. The predicate is hard-coded; inputs
// cannot supply URLs, commands, handlers, assertion paths or private identities.
func Run(parent context.Context, opt Options) Result {
	r := Result{Version: 1, Fixture: opt.Fixture, PlannerVersion: execute.PlannerVersion, Seed: jsonNumber(opt.Seed), Predicate: Predicate{"no-double-A", "duplicate_application", "bin-A", "settled"}, Attempts: []Attempt{}, Totals: map[string]int{Matched: 0, Passed: 0, Other: 0, Uncertain: 0, Error: 0}, Status: "unreproduced"}
	if !Valid(opt) {
		r.Stop = "invalid_options"
		return r
	}
	ctx, cancel := context.WithTimeout(parent, opt.Timeout)
	defer cancel()
	original := Membership{Deliveries: []string{"A", "A", "B", "B", "C", "C", "D", "D", "E", "E", "F", "F"}, Jitter: true}
	r.Original = original
	var best Membership
	exhausted := false
	trial := func(m Membership) (*report.Report, string, bool) {
		if ctx.Err() != nil || len(r.Attempts) >= opt.Trials || r.Requests+len(m.Deliveries) > opt.Requests {
			exhausted = true
			return nil, "", false
		}
		rep, outcome := observe(ctx, opt, m)
		r.Requests += len(m.Deliveries)
		r.Attempts = append(r.Attempts, Attempt{m, outcome})
		r.Totals[outcome]++
		return rep, outcome, true
	}
	repeats := 1
	if opt.Fixture == "scheduler" {
		repeats = 3
	}
	for i := 0; i < repeats; i++ {
		rep, outcome, ran := trial(original)
		if !ran {
			break
		}
		r.OriginalFrequency.Attempts++
		if outcome == Matched {
			r.OriginalFrequency.Matched++
			if r.OriginalReport == nil {
				r.OriginalReport = rep
			}
		}
	}
	if r.OriginalReport == nil {
		r.Stop = "original_not_reproduced"
		if exhausted {
			r.Stop = "budget_exhausted"
		}
		if ctx.Err() != nil {
			r.Stop = "deadline_or_canceled"
		}
		return r
	}
	best = original
	r.ReducedReport = r.OriginalReport
	try := func(candidate Membership) (bool, bool) {
		rep, outcome, ran := trial(candidate)
		if ran && outcome == Matched {
			best = candidate
			r.ReducedReport = rep
			return true, true
		}
		return false, ran && (outcome == Passed || outcome == Other)
	}
	// Minimize independent groups before individual delivery slots.
	for _, key := range []string{"B", "C", "D", "E", "F"} {
		candidate := Membership{Jitter: best.Jitter}
		for _, item := range best.Deliveries {
			if item != key {
				candidate.Deliveries = append(candidate.Deliveries, item)
			}
		}
		if len(candidate.Deliveries) < len(best.Deliveries) {
			try(candidate)
		}
	}
	// The barrier fixture requires intact two-delivery groups in each batch.
	// A single deletion from a pair would change the synchronization contract.
	if best.Jitter {
		try(Membership{Deliveries: best.Deliveries, Jitter: false})
	}
	minimal := false
	for {
		changed, conclusive := false, true
		for i := range best.Deliveries {
			candidate := Membership{Deliveries: append(slices.Clone(best.Deliveries[:i]), best.Deliveries[i+1:]...), Jitter: best.Jitter}
			if !admissible(opt.Fixture, candidate) {
				continue
			}
			matched, confirmed := try(candidate)
			if matched {
				changed = true
				break
			}
			conclusive = conclusive && confirmed
		}
		if !changed {
			minimal = conclusive
			break
		}
	}
	// Count repetitions of the *same* final membership, including its first
	// confirmed trial. Different candidates never enter this denominator.
	for _, attempt := range r.Attempts {
		if reflectMembership(attempt.Membership, best) {
			r.ReducedFrequency.Attempts++
			if attempt.Outcome == Matched {
				r.ReducedFrequency.Matched++
			}
		}
	}
	for i := r.ReducedFrequency.Attempts; i < repeats; i++ {
		_, outcome, ran := trial(best)
		if !ran {
			break
		}
		r.ReducedFrequency.Attempts++
		if outcome == Matched {
			r.ReducedFrequency.Matched++
		}
	}
	r.Reduced = &best
	r.Status = "reproduced"
	r.OneMinimal = minimal && opt.Fixture != "scheduler" && !exhausted
	r.Stop = "search_complete"
	if ctx.Err() != nil {
		r.Stop = "deadline_or_canceled"
	} else if exhausted || len(r.Attempts) >= opt.Trials || r.Requests >= opt.Requests {
		r.Stop = "budget_exhausted"
	}
	return r
}

func Valid(o Options) bool {
	return slices.Contains([]string{"compensated", "barrier", "scheduler"}, o.Fixture) && o.Trials >= 1 && o.Trials <= 64 && o.Requests >= 1 && o.Requests <= 512 && o.Timeout > 0 && o.Timeout <= time.Minute
}
func reflectMembership(a, b Membership) bool {
	return a.Jitter == b.Jitter && slices.Equal(a.Deliveries, b.Deliveries)
}
func admissible(fixture string, m Membership) bool {
	if !slices.Contains(m.Deliveries, "A") {
		return false
	}
	if fixture == "barrier" {
		return false
	}
	return true
}
func jsonNumber(n uint64) string { data, _ := json.Marshal(n); return string(data) }

func observe(ctx context.Context, opt Options, m Membership) (*report.Report, string) {
	handler := demo.NewHandler(demo.Compensated)
	if opt.Fixture != "compensated" {
		handler = newRace(opt.Fixture == "barrier")
	}
	server := httptest.NewServer(handler)
	defer server.Close()
	data := scenarioBytes(server.URL, opt.Seed, m)
	s, err := scenario.Parse(bytes.NewReader(data))
	if err != nil {
		return nil, Error
	}
	result, err := execute.Run(ctx, s)
	if err != nil {
		return nil, Error
	}
	r := report.New(s, result)
	if r.Outcome == execute.Failed && slices.Contains([]string{"connection_refused", "destination_rejected", "tls_verification", "connection_failed", "invalid_request"}, r.Reason) {
		return &r, Error
	}
	if r.Outcome != execute.Completed || r.Counts.ReadsCompleted != len(m.Deliveries) || r.Counts.StatusMismatches != 0 || r.Evidence == nil || r.Evidence.Samples < 1 {
		return &r, Uncertain
	}
	settled, duplicate := false, false
	for _, a := range r.Verification.Assertions {
		if a.PublicID == "settled" {
			settled = a.Outcome == "matched"
		}
		if a.PublicID == "no-double-A" {
			duplicate = a.Outcome == "mismatch"
		}
	}
	if !settled {
		return &r, Uncertain
	}
	if duplicate && r.Verification.Verdict == execute.Fail {
		return &r, Matched
	}
	if r.Verification.Verdict == execute.Pass {
		return &r, Passed
	}
	if r.Verification.Verdict == execute.Fail {
		return &r, Other
	}
	return &r, Uncertain
}

func scenarioBytes(origin string, seed uint64, m Membership) []byte {
	keys := map[string]bool{}
	bodies := []string{}
	for _, key := range m.Deliveries {
		keys[key] = true
		body, _ := json.Marshal(map[string]string{"event_id": "bin-" + key})
		bodies = append(bodies, string(body))
	}
	assertions := []map[string]any{{"public_id": "no-double-A", "path": "/effects/0", "lte": 1}, {"public_id": "settled", "path": "/received", "equals": len(bodies), "role": "completion"}, {"public_id": "expected-reservations", "path": "/reservations", "equals": len(keys)}, {"public_id": "expected-balance", "path": "/remaining", "equals": 8 - len(keys)}}
	for i, key := range []string{"A", "B", "C", "D", "E", "F"} {
		n := 0
		if keys[key] {
			n = 1
		}
		assertions = append(assertions, map[string]any{"public_id": "effect-" + key, "path": "/effects/" + jsonNumber(uint64(i)), "equals": n})
	}
	execution := map[string]any{"request_count": len(bodies), "concurrency": min(2, len(bodies)), "limits": map[string]any{"request_timeout": "1s", "overall_timeout": "2s", "max_response_bytes": 4096}}
	if m.Jitter {
		execution["schedule"] = map[string]any{"order": "listed", "seed": seed, "max_jitter": "1ms"}
	}
	data, _ := json.Marshal(map[string]any{"version": 1, "public_scenario": "reduce-owned", "target": origin, "request": map[string]any{"method": "POST", "path": "/order-events", "expected_statuses": []int{200, 201}, "event_bodies": bodies}, "execution": execution, "verification": map[string]any{"path": "/state", "settle": map[string]string{"interval": "20ms", "deadline": "200ms"}}, "state_assertions": assertions})
	return data
}

// The barrier forces both workers to read before either commits. Without the
// barrier the same stale-read bug is scheduler-sensitive; Gosched is a hint.
func newRace(barrier bool) http.Handler {
	var mu sync.Mutex
	var effects [6]int
	var received int
	var arrivals [6]int
	var release [6]chan struct{}
	for i := range release {
		release[i] = make(chan struct{})
	}
	mux := http.NewServeMux()
	mux.HandleFunc("POST /order-events", func(w http.ResponseWriter, r *http.Request) {
		var event struct {
			ID string `json:"event_id"`
		}
		r.Body = http.MaxBytesReader(w, r.Body, 1024)
		if json.NewDecoder(r.Body).Decode(&event) != nil || len(event.ID) != 5 || event.ID[:4] != "bin-" || event.ID[4] < 'A' || event.ID[4] > 'F' {
			w.WriteHeader(400)
			return
		}
		i := int(event.ID[4] - 'A')
		mu.Lock()
		duplicate := effects[i] > 0
		arrivals[i]++
		if arrivals[i] == 2 {
			close(release[i])
		}
		mu.Unlock()
		if barrier {
			select {
			case <-release[i]:
			case <-r.Context().Done():
				return
			}
		} else {
			runtime.Gosched()
		}
		mu.Lock()
		received++
		if !duplicate {
			effects[i]++
		}
		mu.Unlock()
		w.WriteHeader(200)
	})
	mux.HandleFunc("GET /state", func(w http.ResponseWriter, _ *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		total := 0
		for _, n := range effects {
			total += n
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"received": received, "reservations": total, "remaining": 8 - total, "effects": effects})
	})
	return mux
}
