package scenario

import (
	"encoding/json"
	"regexp"
	"strconv"
	"strings"
	"unicode/utf8"

	"go.yaml.in/yaml/v3"
)

type StateAssertion struct {
	PublicID   string
	Operator   string
	Completion bool
	Path       string
	Equals     any // string, json.Number, bool, or nil (JSON null)
}

var jsonNumber = regexp.MustCompile(`^-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?$`)

func (a *StateAssertion) UnmarshalYAML(n *yaml.Node) error {
	if n.Kind != yaml.MappingNode {
		return fieldError{n.Line, "state assertion must be a mapping"}
	}
	var hasPath, hasOperator bool
	for i := 0; i < len(n.Content); i += 2 {
		key, value := n.Content[i], n.Content[i+1]
		switch key.Value {
		case "path":
			var path yamlText
			if err := path.UnmarshalYAML(value); err != nil {
				return err
			}
			a.Path, hasPath = string(path), true
		case "public_id":
			var id yamlText
			if id.UnmarshalYAML(value) != nil || !ValidID(string(id)) {
				return fieldError{value.Line, "invalid public assertion identifier"}
			}
			a.PublicID = string(id)
		case "role":
			if value.Kind != yaml.ScalarNode || value.Tag != "!!str" || (value.Value != "completion" && value.Value != "invariant") {
				return fieldError{value.Line, "invalid assertion role"}
			}
			a.Completion = value.Value == "completion"
		default:
			if !IsOperator(key.Value) {
				return fieldError{key.Line, "unknown field in state assertion"}
			}
			if hasOperator {
				return fieldError{key.Line, "expected exactly one assertion operator"}
			}
			a.Operator = key.Value
			expected, err := assertionScalar(value)
			if err != nil {
				return err
			}
			a.Equals, hasOperator = expected, true

		}
	}
	if !hasPath || !hasOperator {
		return fieldError{n.Line, "state assertion requires path and equals or another operator"}
	}
	return nil
}

func assertionScalar(n *yaml.Node) (any, error) {
	if n.Kind == yaml.ScalarNode {
		// The YAML resolver can label numbers outside float range as strings.
		if n.Style == 0 && jsonNumber.MatchString(n.Value) {
			return json.Number(n.Value), nil
		}
		switch n.Tag {
		case "!!str":
			return n.Value, nil
		case "!!bool":
			return strings.EqualFold(n.Value, "true"), nil
		case "!!null":
			if n.Value != "" {
				return nil, nil
			}
		}
	}
	return nil, fieldError{n.Line, "state assertion equals requires a string, JSON number, boolean, or explicit null"}
}

func validAssertionScalar(value any) bool {
	switch value := value.(type) {
	case string:
		return utf8.ValidString(value)
	case json.Number:
		return jsonNumber.MatchString(string(value))
	case bool, nil:
		return true
	default:
		return false
	}
}

// PointerTokens decodes the string representation of an RFC 6901 JSON Pointer.
func PointerTokens(path string) ([]string, bool) {
	if path == "" {
		return nil, true
	}
	if path[0] != '/' || !utf8.ValidString(path) {
		return nil, false
	}
	tokens := strings.Split(path[1:], "/")
	for i, token := range tokens {
		for j := 0; j < len(token); j++ {
			if token[j] == '~' {
				j++
				if j == len(token) || (token[j] != '0' && token[j] != '1') {
					return nil, false
				}
			}
		}
		// Decode ~1 before ~0 so ~01 yields a literal ~1.
		tokens[i] = strings.ReplaceAll(strings.ReplaceAll(token, "~1", "/"), "~0", "~")
	}
	return tokens, true
}

const MaxProbes = 8

var publicID = regexp.MustCompile("^[A-Za-z][A-Za-z0-9_.-]{0,47}$")

func ValidID(s string) bool { return publicID.MatchString(s) }

func (s Scenario) Extended() bool {
	if s.PublicScenario != nil {
		return true
	}
	for _, a := range s.StateAssertions {
		if a.PublicID != "" || a.Completion || a.Op() != "equals" {
			return true
		}
	}
	return false
}

func (a StateAssertion) Op() string {
	if a.Operator == "" {
		return "equals"
	}
	return a.Operator
}

func IsOperator(op string) bool {
	switch op {
	case "equals", "not_equals", "gt", "gte", "lt", "lte", "exists", "absent", "length":
		return true
	}
	return false
}

func OrderedNumber(n json.Number) bool {
	if len(n) > 128 || !jsonNumber.MatchString(string(n)) {
		return false
	}
	if i := strings.IndexAny(string(n), "eE"); i >= 0 {
		e, err := strconv.Atoi(string(n[i+1:]))
		return err == nil && e >= -128 && e <= 128
	}
	return true
}

func (a StateAssertion) validOperand() bool {
	switch a.Op() {
	case "equals", "not_equals":
		return validAssertionScalar(a.Equals)
	case "exists", "absent":
		return a.Equals == true
	case "length":
		n, ok := a.Equals.(json.Number)
		v, err := strconv.Atoi(string(n))
		return ok && err == nil && v >= 0 && v <= 1048576 && strconv.Itoa(v) == string(n)
	case "gt", "gte", "lt", "lte":
		n, ok := a.Equals.(json.Number)
		return ok && OrderedNumber(n)
	}
	return false
}
