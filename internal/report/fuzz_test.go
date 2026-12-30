package report

import (
	"encoding/json"
	"github.com/orivstelq/faultline/internal/jsondoc"
	"os"
	"reflect"
	"testing"
)

func FuzzReport(f *testing.F) {
	data, err := os.ReadFile("../../docs/report-example.json")
	if err != nil {
		f.Fatal(err)
	}
	f.Add(data)
	f.Add([]byte("{}"))
	f.Add([]byte(`{"schema_version":1,"planner_version":1}`))
	f.Fuzz(func(t *testing.T, b []byte) {
		if len(b) > 16384 {
			return
		}
		r, err := decode(t.Context(), b)
		if err != nil {
			return
		}
		raw, ok := jsondoc.Parse(t.Context(), b, 8)
		encoded, err := json.Marshal(r)
		typed, valid := jsondoc.Parse(t.Context(), encoded, 8)
		if err != nil || !ok || !valid || !reflect.DeepEqual(raw, typed) {
			t.Fatal("strict shape changed")
		}
	})
}
