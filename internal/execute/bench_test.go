package execute

import (
	"encoding/json"
	"github.com/orivstelq/faultline/internal/scenario"
	"strings"
	"testing"
)

func BenchmarkNested(b *testing.B) {
	data := []byte(strings.Repeat(`{"x":[`, 48) + "9007199254740993" + strings.Repeat("]}", 48))
	for b.Loop() {
		if _, ok := parseEvidence(b.Context(), data); !ok {
			b.Fatal()
		}
	}
}
func BenchmarkTyped(b *testing.B) {
	doc, _ := parseEvidence(b.Context(), []byte(`{"order":{"lines":[{"qty":9007199254740993}]}}`))
	for b.Loop() {
		tokens, _ := scenario.PointerTokens("/order/lines/0/qty")
		v, ok := resolvePointer(doc, tokens)
		if !ok || !scalarEqual(json.Number("9.007199254740993e15"), v) {
			b.Fatal()
		}
	}
}
