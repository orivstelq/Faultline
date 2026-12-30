package report

import (
	"bytes"
	"encoding/json"
	"github.com/orivstelq/faultline/internal/execute"
	"testing"
	"time"
)

func named(t *testing.T) Report {
	r := exampleReport(t)
	d := time.Second
	r.SchemaVersion = 2
	r.Evidence = &Evidence{Scenario: "orders", Attempts: 1, Samples: 1, First: &d, Last: &d}
	for i, id := range []string{"unique", "received"} {
		a := &r.Verification.Assertions[i]
		a.PublicID = id
		a.Role = "invariant"
		a.Operator = "equals"
	}
	roundTrip(t, r)
	return r
}
func TestComparison(t *testing.T) {
	a, b := named(t), named(t)
	v := &b.Verification
	v.Assertions[0].PublicID = "received"
	v.Assertions[1].PublicID = "unique"
	v.Assertions[1].Outcome = "mismatch"
	b.Counts.Assertions.Matched--
	b.Counts.Assertions.Mismatched++
	v.Verdict = execute.Fail
	b.ExitCode = 3
	roundTrip(t, b)
	d := Compare(a, b)
	if d.Change != "observed_degradation" || d.Assertions[0].Candidate.ID != 2 || Compare(b, a).Change != "observed_improvement" {
		t.Fatal(d)
	}
	if s := Summarize([]Overview{Describe(a), Describe(b)}, []int{3}); s.Failed != 1 || s.Verdict != execute.Fail {
		t.Fatal(s)
	}
	if s := Summarize([]Overview{Describe(a)}, []int{2}); s.Verdict != execute.Inconclusive {
		t.Fatal(s)
	}
	b.Evidence.Scenario = "inventory"
	if Compare(a, b).Change != "incompatible" {
		t.Fatal()
	}
	legacy := exampleReport(t)
	d = Compare(legacy, a)
	if d.Base.Evidence != nil || len(d.Assertions) != 4 || d.Assertions[0].Match != "uncertain" {
		t.Fatal(d)
	}
}
func TestStrictMetadata(t *testing.T) {
	data, _ := json.Marshal(named(t))
	for _, pair := range [][2]string{{"unique", "received"}, {"invariant", "invalid"}, {`"samples":1`, `"samples":0`}, {`"operator":"equals",`, ""}, {`"attempts":1`, `"attempts":9`}, {`"schema_version":2`, `"schema_version":1`}} {
		changed := bytes.Replace(data, []byte(pair[0]), []byte(pair[1]), 1)
		if _, err := decode(t.Context(), changed); err == nil {
			t.Error(pair)
		}
	}
}
func BenchmarkCompare(b *testing.B) {
	a := Report{Verification: Verification{Assertions: make([]Assertion, 1000)}}
	for b.Loop() {
		Compare(a, a)
	}
}

func TestReorderedAndEscaped(t *testing.T) {
	r := named(t)
	b, err := json.Marshal(r)
	if err != nil {
		t.Fatal(err)
	}
	var fields map[string]json.RawMessage
	if json.Unmarshal(b, &fields) != nil {
		t.Fatal()
	}
	reordered, _ := json.Marshal(fields)
	data := bytes.Replace(reordered, []byte("unique"), []byte(`\u0075nique`), 1)
	if _, err := Read(t.Context(), bytes.NewReader(data)); err != nil {
		t.Fatal(err)
	}
	for _, key := range []string{"counts", "evidence", "verification", "plan"} {
		d := append([]byte(`{"`+key+`":{},`), data[1:]...)
		if _, err := Read(t.Context(), bytes.NewReader(d)); err == nil {
			t.Error(key)
		}
	}
}
