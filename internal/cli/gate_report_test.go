package cli

import (
	"bytes"
	"strings"
	"testing"
)

func TestGateReportExportsRetainFailure(t *testing.T) {
	for _, format := range []string{"json", "markdown", "junit"} {
		var out, diag bytes.Buffer
		code := Run([]string{"gate-report", "../../site/inspector/examples/compensated.json", "--format", format}, &out, &diag)
		if code != 3 || !strings.Contains(out.String(), "effect-A") {
			t.Fatalf("%s: code=%d %s %s", format, code, out.String(), diag.String())
		}
	}
}
