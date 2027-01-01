package reduce

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"slices"
	"strconv"

	"github.com/orivstelq/faultline/internal/execute"
	"github.com/orivstelq/faultline/internal/jsondoc"
	"github.com/orivstelq/faultline/internal/localfile"
)

const maxReplayBytes = 256 * 1024

var errReplay = errors.New("invalid or incompatible owned reduction result")

// LoadReplay accepts only the recognized owned fixture, planner, predicate,
// seed and a bounded subsequence of the original public aliases. Other data
// from an imported result is never executed or echoed.
func LoadReplay(ctx context.Context, path string, opt Options) (Options, Membership, error) {
	f, err := localfile.Open(path)
	if err != nil {
		return opt, Membership{}, errReplay
	}
	defer f.Close()
	data, err := io.ReadAll(io.LimitReader(f, maxReplayBytes+1))
	if err != nil || len(data) > maxReplayBytes {
		return opt, Membership{}, errReplay
	}
	doc, ok := jsondoc.Parse(ctx, data, 16)
	if !ok {
		return opt, Membership{}, errReplay
	}
	m, ok := doc.(map[string]any)
	if !ok {
		return opt, Membership{}, errReplay
	}
	if m["version"] != json.Number("1") || m["planner_version"] != json.Number(strconv.Itoa(execute.PlannerVersion)) || m["status"] != "reproduced" {
		return opt, Membership{}, errReplay
	}
	predicate, ok := m["predicate"].(map[string]any)
	if !ok || len(predicate) != 4 || predicate["assertion"] != "no-double-A" || predicate["class"] != "duplicate_application" || predicate["identity"] != "bin-A" || predicate["completion"] != "settled" {
		return opt, Membership{}, errReplay
	}
	fixture, ok := m["fixture"].(string)
	if !ok {
		return opt, Membership{}, errReplay
	}
	opt.Fixture = fixture
	seed, ok := m["seed"].(string)
	if !ok {
		return opt, Membership{}, errReplay
	}
	opt.Seed, err = strconv.ParseUint(seed, 10, 64)
	if err != nil || strconv.FormatUint(opt.Seed, 10) != seed || !Valid(opt) {
		return opt, Membership{}, errReplay
	}
	raw, ok := m["reduced"].(map[string]any)
	if !ok || len(raw) != 2 {
		return opt, Membership{}, errReplay
	}
	jitter, ok := raw["jitter"].(bool)
	if !ok {
		return opt, Membership{}, errReplay
	}
	items, ok := raw["deliveries"].([]any)
	if !ok || len(items) < 1 || len(items) > 12 {
		return opt, Membership{}, errReplay
	}
	membership := Membership{Jitter: jitter}
	last := ""
	counts := map[string]int{}
	for _, item := range items {
		key, ok := item.(string)
		if !ok || len(key) != 1 || key < "A" || key > "F" || key < last || counts[key] >= 2 {
			return opt, Membership{}, errReplay
		}
		membership.Deliveries = append(membership.Deliveries, key)
		counts[key]++
		last = key
	}
	if !slices.Contains(membership.Deliveries, "A") {
		return opt, Membership{}, errReplay
	}
	if opt.Fixture == "barrier" {
		for _, count := range counts {
			if count != 2 {
				return opt, Membership{}, errReplay
			}
		}
	}
	return opt, membership, nil
}

// Replay reruns only a validated public membership on freshly owned services.
// Its frequency concerns the imported membership, not a new minimality search.
func Replay(parent context.Context, opt Options, m Membership) Result {
	r := Result{Version: 1, Fixture: opt.Fixture, PlannerVersion: execute.PlannerVersion, Seed: jsonNumber(opt.Seed), Predicate: Predicate{"no-double-A", "duplicate_application", "bin-A", "settled"}, Original: m, Attempts: []Attempt{}, Totals: map[string]int{Matched: 0, Passed: 0, Other: 0, Uncertain: 0, Error: 0}, Status: "unreproduced", Stop: "replay_complete"}
	ctx, cancel := context.WithTimeout(parent, opt.Timeout)
	defer cancel()
	repeats := 1
	if opt.Fixture == "scheduler" {
		repeats = 3
	}
	for i := 0; i < repeats; i++ {
		if ctx.Err() != nil {
			r.Stop = "deadline_or_canceled"
			break
		}
		if len(r.Attempts) >= opt.Trials || r.Requests+len(m.Deliveries) > opt.Requests {
			r.Stop = "budget_exhausted"
			break
		}
		rep, outcome := observe(ctx, opt, m)
		r.Requests += len(m.Deliveries)
		r.Attempts = append(r.Attempts, Attempt{m, outcome})
		r.Totals[outcome]++
		r.OriginalFrequency.Attempts++
		if outcome == Matched {
			r.OriginalFrequency.Matched++
			if r.OriginalReport == nil {
				r.OriginalReport = rep
				r.ReducedReport = rep
				r.Reduced = &m
				r.Status = "reproduced"
			}
		}
	}
	r.ReducedFrequency = r.OriginalFrequency
	return r
}
