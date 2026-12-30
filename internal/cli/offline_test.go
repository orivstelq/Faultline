package cli

import (
	"bytes"
	"encoding/json"
	"encoding/xml"
	"github.com/orivstelq/faultline/internal/demo"
	"github.com/orivstelq/faultline/internal/report"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestWorkbench(t *testing.T) {
	dir := t.TempDir()
	cmd := func(code int, args ...string) []byte {
		t.Helper()
		var out, diag bytes.Buffer
		if got := Run(args, &out, &diag); got != code {
			t.Fatalf("%s: %d %s %s", args[0], got, diag.String(), out.String())
		}
		return out.Bytes()
	}
	save := func(name string, data []byte) string {
		file := filepath.Join(dir, name)
		if err := os.WriteFile(file, data, 0600); err != nil {
			t.Fatal(err)
		}
		return file
	}
	var paths []string
	for _, tc := range []struct {
		mode       demo.Mode
		file, port string
		code       int
	}{
		{demo.Inventory, "inventory", "8084", 0}, {demo.Oversell, "inventory", "8084", 3}, {demo.Fulfillment, "fulfillment", "8085", 0}, {demo.Stalled, "fulfillment", "8085", 1},
	} {
		server := httptest.NewServer(demo.NewHandler(tc.mode))
		data, err := os.ReadFile("../../examples/" + tc.file + ".yaml")
		if err != nil {
			t.Fatal(err)
		}
		path := save("scenario.yaml", bytes.Replace(data, []byte("http://127.0.0.1:"+tc.port), []byte(server.URL), 1))
		out := cmd(tc.code, "run", path, "--format", "json")
		server.Close()
		if bytes.Contains(out, []byte("/state")) || bytes.Contains(out, []byte("event_id")) {
			t.Fatal("redaction")
		}
		paths = append(paths, save(string(tc.mode)+".json", out))
	}
	var d report.Comparison
	if json.Unmarshal(cmd(0, "diff", paths[0], paths[1]), &d) != nil || d.Change != "observed_degradation" {
		t.Fatal(d)
	}
	inputs := append([]string{"summarize"}, paths...)
	var summary report.Summary
	if json.Unmarshal(cmd(3, inputs...), &summary) != nil || summary.Incomplete != 1 || summary.Failed != 1 || summary.Reports[3].Evidence.Samples != 8 {
		t.Fatal(summary)
	}
	var suite struct {
		Cases []testCase `xml:"testcase"`
	}
	if xml.Unmarshal(cmd(3, append(inputs, "--format", "junit")...), &suite) != nil || len(suite.Cases) != 4 || suite.Cases[1].Failure == "" || suite.Cases[3].Error == "" {
		t.Fatal(suite)
	}
	if !strings.Contains(string(cmd(3, append(inputs, "--format", "markdown")...)), "INCONCLUSIVE") {
		t.Fatal()
	}
	cmd(2, "diff", paths[0])
	cmd(2, "summarize")
	future := save("future.json", []byte(`{"schema_version":3,"planner_version":1}`))
	cmd(1, "summarize", future)
}
