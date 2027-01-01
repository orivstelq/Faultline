package reduce

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"testing"
	"time"
)

func TestOwnedDeterministicFixtures(t *testing.T) {
	for _, fixture := range []string{"compensated", "barrier"} {
		t.Run(fixture, func(t *testing.T) {
			r := Run(context.Background(), Options{fixture, 42, 32, 400, 5 * time.Second})
			if r.Status != "reproduced" || r.Reduced == nil || !slices.Equal(r.Reduced.Deliveries, []string{"A", "A"}) || r.Reduced.Jitter || !r.OneMinimal || r.OriginalFrequency.Matched != 1 {
				t.Fatalf("unexpected result %+v", r)
			}
			if r.ReducedReport.Counts.ReadsCompleted != 2 {
				t.Fatal("incomplete deliveries")
			}
			for _, a := range r.ReducedReport.Verification.Assertions {
				if a.PublicID == "no-double-A" && a.Outcome != "mismatch" || a.PublicID == "settled" && a.Outcome != "matched" {
					t.Fatal(a)
				}
			}
			if fixture == "compensated" && r.Totals[Passed] != 2 {
				t.Fatal("single deletions not tested")
			}
		})
	}
}
func TestReductionBudgetAndCancellation(t *testing.T) {
	r := Run(context.Background(), Options{"compensated", 42, 1, 12, time.Second})
	if r.Status != "reproduced" || r.OneMinimal || len(r.Attempts) != 1 || r.Requests != 12 || r.Stop != "budget_exhausted" {
		t.Fatal(r)
	}
	r = Run(context.Background(), Options{"compensated", 42, 10, 1, time.Second})
	if r.Status != "unreproduced" || len(r.Attempts) != 0 {
		t.Fatal(r)
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	r = Run(ctx, Options{"barrier", 42, 32, 400, time.Second})
	if len(r.Attempts) != 0 || r.Status != "unreproduced" {
		t.Fatal(r)
	}
}
func TestSchedulerDoesNotClaimDeterministicMinimality(t *testing.T) {
	r := Run(context.Background(), Options{"scheduler", 42, 32, 400, 5 * time.Second})
	if r.OneMinimal || r.OriginalFrequency.Attempts != 3 || r.OriginalFrequency.Matched > 3 {
		t.Fatal(r)
	}
}

func TestOwnedReplayRejectsForeignMembership(t *testing.T) {
	opt := Options{"compensated", 42, 32, 400, 5 * time.Second}
	r := Run(context.Background(), opt)
	path := filepath.Join(t.TempDir(), "result.json")
	data, _ := json.Marshal(r)
	if err := os.WriteFile(path, data, 0600); err != nil {
		t.Fatal(err)
	}
	replay, m, err := LoadReplay(context.Background(), path, opt)
	if err != nil {
		t.Fatal(err)
	}
	result := Replay(context.Background(), replay, m)
	if result.Status != "reproduced" || result.OneMinimal || result.OriginalFrequency.Matched != 1 {
		t.Fatal(result)
	}
	r.Reduced.Deliveries = []string{"A", "private-value"}
	data, _ = json.Marshal(r)
	if err := os.WriteFile(path, data, 0600); err != nil {
		t.Fatal(err)
	}
	if _, _, err := LoadReplay(context.Background(), path, opt); err == nil {
		t.Fatal("foreign alias accepted")
	}
}
func TestCanceledReductionJoinsWorkers(t *testing.T) {
	opt := Options{"barrier", 42, 32, 400, 5 * time.Second}
	// Warm the HTTP runtime, then interrupt five fresh owned trials.
	_ = Run(context.Background(), opt)
	baseline := runtime.NumGoroutine()
	for i := 0; i < 5; i++ {
		ctx, cancel := context.WithCancel(context.Background())
		done := make(chan Result, 1)
		go func() { done <- Run(ctx, opt) }()
		time.Sleep(time.Millisecond)
		cancel()
		select {
		case <-done:
		case <-time.After(2 * time.Second):
			t.Fatal("reducer did not return")
		}
	}
	deadline := time.Now().Add(time.Second)
	for runtime.NumGoroutine() > baseline+3 && time.Now().Before(deadline) {
		time.Sleep(10 * time.Millisecond)
	}
	if workers := runtime.NumGoroutine(); workers > baseline+3 {
		t.Fatalf("retained goroutines: before %d after %d", baseline, workers)
	}
}
