package scenario

import (
	"go.yaml.in/yaml/v3"
	"strings"
	"testing"
)

func FuzzScenario(f *testing.F) {
	f.Add(valid)
	f.Add(strings.Replace(valid, "equals: pending", "exists: true", 1))
	f.Fuzz(func(t *testing.T, s string) {
		if len(s) > 8192 {
			return
		}
		parsed, err := Parse(strings.NewReader(s))
		if err != nil {
			return
		}
		// Differential check against the old second decode with KnownFields.
		d := yaml.NewDecoder(strings.NewReader(s))
		d.KnownFields(true)
		if d.Decode(new(Scenario)) != nil || parsed.Validate() != nil {
			t.Fatal("inconsistent decoding")
		}
	})
}
func FuzzPointer(f *testing.F) {
	for _, p := range []string{"", "/", "/a~1b/2", "/~0", "~"} {
		f.Add(p)
	}
	f.Fuzz(func(t *testing.T, s string) {
		if len(s) > 4096 {
			return
		}
		tokens, ok := PointerTokens(s)
		if !ok {
			return
		}
		var b strings.Builder
		for _, token := range tokens {
			b.WriteByte('/')
			b.WriteString(strings.ReplaceAll(strings.ReplaceAll(token, "~", "~0"), "/", "~1"))
		}
		if b.String() != s {
			t.Fatal("pointer did not round trip")
		}
	})
}
func TestUnknownNested(t *testing.T) {
	for _, pair := range [][2]string{{"limits:", "schedule: {private-field: 1}\n  limits:"}, {"request_timeout:", "private-field: 2s\n    request_timeout:"}, {"verification:", "verification:\n  settle: {private-field: 1}"}, {"method:", "private-field: x\n  method:"}} {
		_, err := Parse(strings.NewReader(strings.Replace(valid, pair[0], pair[1], 1)))
		if err == nil || !strings.Contains(err.Error(), "unknown field") || strings.Contains(err.Error(), "private-field") {
			t.Error(err)
		}
	}
}

func TestSettlingPolicy(t *testing.T) {
	for _, policy := range []string{"{interval: 9ms, deadline: 1s}", "{interval: 1s, deadline: 1s}", "{interval: 10ms, deadline: 11s}", "{interval: 10ms}", "{deadline: 1s}", "{}"} {
		input := strings.Replace(valid, "verification:", "verification:\n  settle: "+policy, 1)
		if _, err := Parse(strings.NewReader(input)); err == nil {
			t.Error("missing completion", policy)
		}
		input = strings.Replace(input, "equals: pending", "equals: pending\n    role: completion", 1)
		if _, err := Parse(strings.NewReader(input)); err == nil {
			t.Error(policy)
		}
	}
}
