package cli

import (
	"bytes"
	"github.com/orivstelq/faultline/internal/buildinfo"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestReleasePlans(t *testing.T) {
	files, _ := filepath.Glob("testdata/*.golden")
	if len(files) != 6 {
		t.Fatal(files)
	}
	for _, file := range files {
		want, err := os.ReadFile(file)
		if err != nil {
			t.Fatal(err)
		}
		scenario, err := filepath.Abs("../../examples/" + strings.TrimSuffix(filepath.Base(file), ".golden") + ".yaml")
		if err != nil {
			t.Fatal(err)
		}
		var out, diag bytes.Buffer
		if Run([]string{"plan", scenario}, &out, &diag) != 0 || !bytes.Equal(out.Bytes(), bytes.Replace(want, []byte("0.1.0"), []byte(buildinfo.Version()), 1)) {
			t.Errorf("plan changed: %s %s", file, diag.String())
		}
	}
}
