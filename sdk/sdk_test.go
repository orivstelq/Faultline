package sdk_test

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"net/http/httptest"
	"os"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/orivstelq/faultline/internal/cli"
	"github.com/orivstelq/faultline/internal/demo"
	"github.com/orivstelq/faultline/sdk"
)

func fixture(t *testing.T, origin string) sdk.Scenario {
	t.Helper()
	data, err := os.ReadFile("../examples/effects.yaml")
	if err != nil {
		t.Fatal(err)
	}
	raw := strings.ReplaceAll(string(data), "http://127.0.0.1:8086", origin)
	s, err := sdk.ParseScenario(strings.NewReader(raw))
	if err != nil {
		t.Fatal(err)
	}
	return s
}
func TestSDKRunPlanCompareAndRoundTrip(t *testing.T) {
	a := httptest.NewServer(demo.NewHandler(demo.Balanced))
	defer a.Close()
	b := httptest.NewServer(demo.NewHandler(demo.Compensated))
	defer b.Close()
	ctx := context.Background()
	planned, err := sdk.Plan(fixture(t, a.URL))
	if err != nil || planned.ExitCode() != 0 || planned.Verdict() != sdk.NotEvaluated {
		t.Fatal(err, planned.Overview())
	}
	correct, err := sdk.Run(ctx, fixture(t, a.URL))
	if err != nil || correct.Verdict() != sdk.Pass {
		t.Fatal(err, correct.Overview())
	}
	broken, err := sdk.Run(ctx, fixture(t, b.URL))
	if err != nil || broken.Verdict() != sdk.Fail || broken.ExitCode() != 3 {
		t.Fatal(err, broken.Overview())
	}
	data, err := json.Marshal(broken)
	if err != nil {
		t.Fatal(err)
	}
	var restored sdk.Report
	if err = json.Unmarshal(data, &restored); err != nil {
		t.Fatal(err)
	}
	pair, err := sdk.Compare(correct, restored)
	if err != nil || !pair.ScheduleEqual || pair.Change != "observed_degradation" {
		t.Fatal(err, pair)
	}
	// Compare identical imported artifacts through the real CLI entry point.
	dir := t.TempDir()
	first := dir + "/a.json"
	second := dir + "/b.json"
	ca, _ := json.Marshal(correct)
	if err = os.WriteFile(first, ca, 0600); err != nil {
		t.Fatal(err)
	}
	if err = os.WriteFile(second, data, 0600); err != nil {
		t.Fatal(err)
	}
	var cliOut, diag bytes.Buffer
	if cli.Run([]string{"diff", first, second}, &cliOut, &diag) != 0 {
		t.Fatal(diag.String())
	}
	sdkOut, _ := json.Marshal(pair)
	if !bytes.Equal(bytes.TrimSpace(cliOut.Bytes()), sdkOut) {
		t.Fatal("comparison parity")
	}
	if _, err = sdk.ParseScenario(strings.NewReader("version: 1\ntarget: http://example.invalid")); err == nil {
		t.Fatal("accepted invalid target")
	}
	if _, err = json.Marshal(sdk.Report{}); err == nil || (sdk.Report{}).ExitCode() == 0 {
		t.Fatal("zero report")
	}
}
func TestSDKConcurrentPlanAndCancellation(t *testing.T) {
	s := fixture(t, "http://127.0.0.1:8086")
	var wg sync.WaitGroup
	for i := 0; i < 12; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			r, err := sdk.Plan(s)
			if err != nil || r.Overview().Counts.Planned != 12 {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if _, err := sdk.Run(ctx, s); !errors.Is(err, context.Canceled) {
		t.Fatal(err)
	}
	server := httptest.NewServer(demo.NewHandler(demo.RaceBuggy))
	defer server.Close()
	data, err := os.ReadFile("../examples/duplicate-fixed.yaml")
	if err != nil {
		t.Fatal(err)
	}
	raw := strings.ReplaceAll(string(data), "http://127.0.0.1:8082", server.URL)
	raw = strings.Replace(raw, "between_requests: 100ms", "between_requests: 2s", 1)
	slow, err := sdk.ParseScenario(strings.NewReader(raw))
	if err != nil {
		t.Fatal(err)
	}
	ctx, cancel = context.WithTimeout(context.Background(), 50*time.Millisecond)
	defer cancel()
	r, err := sdk.Run(ctx, slow)
	if err != nil || r.ExitCode() == 0 {
		t.Fatal(err, r.Overview())
	}
}
