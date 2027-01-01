package cli

import (
	"encoding/xml"
	"fmt"
	"github.com/orivstelq/faultline/internal/report"
	"strings"
)

type testCase struct {
	Name    string `xml:"name,attr"`
	Failure string `xml:"failure,omitempty"`
	Error   string `xml:"error,omitempty"`
	Skip    string `xml:"skipped,omitempty"`
	Output  string `xml:"system-out"`
}

type testSuite struct {
	XMLName  xml.Name   `xml:"testsuite"`
	Name     string     `xml:"name,attr"`
	Tests    int        `xml:"tests,attr"`
	Failures int        `xml:"failures,attr"`
	Errors   int        `xml:"errors,attr"`
	Skipped  int        `xml:"skipped,attr"`
	Cases    []testCase `xml:"testcase"`
}

func export(s report.Summary, format string) ([]byte, error) {
	suite := testSuite{Name: "Faultline", Tests: len(s.Reports) + len(s.Incompatible)}
	var md strings.Builder
	fmt.Fprintf(&md, "## Faultline · %s\n\n| Input | Scenario | Execution | Verification | Evidence |\n|---|---|---|---|---|\n", s.Verdict)
	// Only closed enums and validated ASCII identifiers inside code spans.
	j := 0
	for i := 1; i <= suite.Tests; i++ {
		o := report.Overview{Scenario: "-", Execution: "unknown", Verdict: "INCOMPATIBLE", Completeness: "unknown"}
		if j < len(s.Incompatible) && i == s.Incompatible[j] {
			j++
		} else {
			o = s.Reports[i-j-1]
		}
		if o.Scenario == "" {
			o.Scenario = "-"
		}
		fmt.Fprintf(&md, "| %d | `%s` | `%s` | `%s` | `%s` |\n", i, o.Scenario, o.Execution, o.Verdict, o.Completeness)
		tc := testCase{Name: fmt.Sprintf("%d %s", i, o.Scenario), Output: fmt.Sprintf("%s %s %s", o.Execution, o.Verdict, o.Completeness)}
		switch {
		case o.Verdict == "FAIL":
			tc.Failure = tc.Output
			suite.Failures++
		case o.Verdict == "INCOMPATIBLE" || o.Verdict == "INCONCLUSIVE" || o.Completeness == "incomplete":
			tc.Error = tc.Output
			suite.Errors++
		case o.Verdict == "NOT_EVALUATED":
			tc.Skip = tc.Output
			suite.Skipped++
		}
		suite.Cases = append(suite.Cases, tc)
	}
	if format == "markdown" {
		return []byte(md.String()), nil
	}
	return xml.MarshalIndent(suite, "", "  ")
}
