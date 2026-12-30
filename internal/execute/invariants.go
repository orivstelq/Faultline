package execute

import (
	"context"
	"encoding/json"
	"github.com/orivstelq/faultline/internal/scenario"
	"math/big"
	"reflect"
	"strconv"
)

func evaluate(ctx context.Context, document any, s scenario.Scenario, v *VerificationResult) {
	var violated, missing, pending, limited bool
	for i, a := range s.StateAssertions {
		if ctx.Err() != nil {
			return
		}
		tokens, _ := scenario.PointerTokens(a.Path)
		actual, found := resolvePointer(document, tokens)
		outcome := compare(a, actual, found)
		if outcome == "" {
			limited = true
			break
		}
		v.Assertions[i] = outcome
		if a.Completion {
			pending = pending || outcome != Matched
		} else {
			violated = violated || outcome == Mismatch
			missing = missing || outcome == Missing
		}
	}
	switch {
	case violated && s.Extended():
		v.Verdict = Fail
	case limited:
		v.Reason = "numeric_limit"
	case missing:
		v.Reason = "missing_evidence"
	case violated:
		v.Verdict = Fail
	case pending:
		v.Reason = "pending"
	default:
		v.Verdict = Pass
	}
}

func compare(a scenario.StateAssertion, actual any, found bool) AssertionOutcome {
	match := false
	op := a.Op()
	switch {
	case op == "exists":
		match = found
	case op == "absent":
		match = !found
	case !found:
		return Missing
	case op == "equals":
		match = scalarEqual(a.Equals, actual)
	case op == "not_equals":
		match = reflect.TypeOf(actual) == reflect.TypeOf(a.Equals) && !scalarEqual(a.Equals, actual)
	case op == "length":
		items, ok := actual.([]any)
		match = ok && strconv.Itoa(len(items)) == string(a.Equals.(json.Number))
	default:
		n, ok := actual.(json.Number)
		if !ok {
			return Mismatch
		}
		if !scenario.OrderedNumber(n) {
			return ""
		}
		x, validX := new(big.Rat).SetString(string(n))
		y, validY := new(big.Rat).SetString(string(a.Equals.(json.Number)))
		if !validX || !validY {
			return ""
		}
		c := x.Cmp(y)
		switch op {
		case "lt":
			match = c < 0
		case "lte":
			match = c <= 0
		case "gt":
			match = c > 0
		case "gte":
			match = c >= 0
		}
	}
	if match {
		return Matched
	}
	return Mismatch
}
