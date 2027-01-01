package gate

import (
	"bytes"
	"context"
	"encoding/json"
	"os"
	"testing"
)

func TestDecisionImportRejectsTamperedStatusAndEvidence(t *testing.T) {
	data, err := os.ReadFile("../../site/inspector/examples/compensated.json")
	if err != nil {
		t.Fatal(err)
	}
	d, err := ReadDecision(context.Background(), bytes.NewReader(data))
	if err != nil || d.Status != Fail {
		t.Fatalf("%v %s", err, d.Status)
	}
	for _, alter := range []func(*Decision){func(d *Decision) { d.Status = Pass; d.ExitCode = 0 }, func(d *Decision) { d.Runs[0].Candidate.Verification.Assertions[0].Outcome = "missing" }, func(d *Decision) { d.Reasons = nil }, func(d *Decision) { d.Runs = append(d.Runs, d.Runs[0]) }, func(d *Decision) { d.Version = 2 }} {
		var changed Decision
		if err := json.Unmarshal(data, &changed); err != nil {
			t.Fatal(err)
		}
		alter(&changed)
		encoded, _ := json.Marshal(changed)
		if _, err := ReadDecision(context.Background(), bytes.NewReader(encoded)); err == nil {
			t.Fatal("accepted tampered decision")
		}
	}
}
