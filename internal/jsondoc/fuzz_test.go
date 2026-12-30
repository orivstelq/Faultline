package jsondoc

import (
	"encoding/json"
	"testing"
)

func FuzzDocument(f *testing.F) {
	f.Add([]byte(`{"lines":[null,1.0,true,"é"]}`))
	f.Add([]byte(`{"x":1,"x":2}`))
	f.Fuzz(func(t *testing.T, data []byte) {
		if len(data) > 8192 {
			return
		}
		doc, ok := Parse(t.Context(), data, 128)
		if !ok {
			return
		}
		encoded, err := json.Marshal(doc)
		if err != nil {
			t.Fatal(err)
		}
		if _, ok := Parse(t.Context(), encoded, 128); !ok {
			t.Fatal("round trip")
		}
	})
}
