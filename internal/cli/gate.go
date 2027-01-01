package cli

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"strings"

	"github.com/orivstelq/faultline/internal/gate"
)

const gateHelp = "Usage: faultline gate POLICY.json\n\nExecute reviewed private scenarios and emit a policy decision as JSON.\n"

func runGate(ctx context.Context, args []string, stdout, stderr io.Writer) int {
	if len(args) == 1 && (args[0] == "--help" || args[0] == "-h") {
		return write(stdout, stderr, gateHelp)
	}
	if len(args) != 1 || args[0] == "" || strings.HasPrefix(args[0], "-") {
		fmt.Fprint(stderr, gateHelp)
		return exitUsage
	}
	d := gate.Evaluate(ctx, args[0])
	fmt.Fprintf(stderr, "Gate %s (%d run(s))\n", d.Status, len(d.Runs))
	for _, reason := range d.Reasons {
		fmt.Fprintf(stderr, "  %s %s %s %s\n", reason.Scenario, reason.Side, reason.Status, reason.Code)
	}
	if json.NewEncoder(stdout).Encode(d) != nil {
		return diagnostic(stderr, "could not write gate decision")
	}
	return d.ExitCode
}
