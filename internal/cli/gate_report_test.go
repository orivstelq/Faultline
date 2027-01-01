package cli

import (
	"bytes"
	"path/filepath"
	"strings"
	"testing"
)

func TestGateReportExportsRetainFailure(t *testing.T) {
	// Resolve the fixture before passing it to the strict local-file loader.
	// Windows deliberately rejects paths containing parent traversal.
	fixture, err := filepath.Abs(filepath.Join("..", "..", "site", "inspector", "examples", "compensated.json"))
	if err != nil {
		t.Fatal(err)
	}
	for _, format := range []string{"json", "markdown", "junit"} {
		var out, diag bytes.Buffer
		code := Run([]string{"gate-report", fixture, "--format", format}, &out, &diag)
		if code != 3 || !strings.Contains(out.String(), "effect-A") {
			t.Fatalf("%s: code=%d %s %s", format, code, out.String(), diag.String())
		}
	}
}
