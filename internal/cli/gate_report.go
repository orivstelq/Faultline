package cli

import (
	"context"
	"encoding/json"
	"encoding/xml"
	"fmt"
	"io"
	"regexp"
	"strings"

	"github.com/orivstelq/faultline/internal/gate"
)

const gateReportHelp = "Usage: faultline gate-report DECISION.json [--format json|markdown|junit] [--base COMMIT] [--candidate COMMIT]\n"

var commitID = regexp.MustCompile(`^(?:[0-9a-f]{40}|[0-9a-f]{64})$`)

func runGateReport(ctx context.Context, args []string, stdout, stderr io.Writer) int {
	if len(args) == 1 && (args[0] == "--help" || args[0] == "-h") {
		return write(stdout, stderr, gateReportHelp)
	}
	if len(args) == 0 || strings.HasPrefix(args[0], "-") || len(args)%2 != 1 {
		write(stderr, stderr, gateReportHelp)
		return exitUsage
	}
	format, base, candidate := "json", "unavailable", "unavailable"
	seen := map[string]bool{}
	for i := 1; i < len(args); i += 2 {
		if seen[args[i]] {
			return exitUsage
		}
		seen[args[i]] = true
		switch args[i] {
		case "--format":
			format = args[i+1]
		case "--base", "--candidate":
			if !commitID.MatchString(args[i+1]) {
				return exitUsage
			}
			if args[i] == "--base" {
				base = args[i+1]
			} else {
				candidate = args[i+1]
			}
		default:
			return exitUsage
		}
	}
	d, err := gate.LoadDecision(ctx, args[0])
	if err != nil {
		if ctx.Err() != nil {
			return 130
		}
		return diagnostic(stderr, "invalid or incompatible gate decision")
	}
	var data []byte
	switch format {
	case "json":
		data, err = json.Marshal(d)
	case "markdown", "junit":
		data, err = exportGate(d, format, base, candidate)
	default:
		return exitUsage
	}
	if err != nil || write(stdout, stderr, string(data)+"\n") != 0 {
		return exitFailure
	}
	return d.ExitCode
}

func exportGate(d gate.Decision, format, base, candidate string) ([]byte, error) {
	var md strings.Builder
	fmt.Fprintf(&md, "## Faultline gate · %s\n\n- Base revision `%s`\n- Candidate revision `%s`\n- Comparison `%s`\n\n", d.Status, base, candidate, d.Comparison)
	fmt.Fprintln(&md, "| Scenario | Contract | Checks | First violated contract | Missing / pending |\n|---|---|---|---|---|")
	for _, run := range d.Runs {
		first, missing, checks := "—", []string{}, []string{}
		if run.Candidate != nil {
			for _, delivery := range run.Candidate.Deliveries {
				if delivery.StatusCheck == "mismatch" && first == "—" {
					first = fmt.Sprintf("delivery #%d HTTP status", delivery.Sequence)
				}
			}
			for _, a := range run.Candidate.Verification.Assertions {
				id := a.PublicID
				if id == "" {
					id = fmt.Sprintf("assertion-%d", a.ID)
				}
				checks = append(checks, fmt.Sprintf("`%s` (%s)", id, a.Outcome))
				if a.Outcome == "mismatch" && a.Role == "invariant" && first == "—" {
					first = "`" + id + "`"
				}
				if a.Outcome == "missing" || a.Outcome == "not_evaluated" || a.Role == "completion" && a.Outcome != "matched" {
					missing = append(missing, "`"+id+"`")
				}
			}
		} else {
			missing = append(missing, "entire run")
		}
		fmt.Fprintf(&md, "| `%s` | `%s` | %s | %s | %s |\n", run.Scenario, run.Revision, strings.Join(checks, ", "), first, strings.Join(missing, ", "))
	}
	if len(d.Runs) == 0 {
		fmt.Fprintln(&md, "| — | — | — | — | no required run completed |")
	}
	for _, reason := range d.Reasons {
		fmt.Fprintf(&md, "\n- `%s` `%s` `%s` `%s`", reason.Scenario, reason.Side, reason.Status, reason.Code)
	}
	fmt.Fprintln(&md, "\n\nReplay with the reviewed private scenario and `faultline replay SCENARIO --from candidate.json` against a fresh fixture, using the artifact directory.\n\nRetained evidence: `faultline-evidence/decision.json` and embedded redacted reports. Multi-run exports use numbered candidate filenames.")
	if format == "markdown" {
		return []byte(md.String()), nil
	}
	tc := testCase{Name: "required gate", Output: md.String()}
	suite := testSuite{Name: "Faultline gate", Tests: 1, Cases: []testCase{tc}}
	if d.Status == gate.Fail {
		suite.Failures = 1
		suite.Cases[0].Failure = "required contract violated"
	} else if d.Status != gate.Pass {
		suite.Errors = 1
		suite.Cases[0].Error = d.Status
	}
	return xml.MarshalIndent(suite, "", "  ")
}
