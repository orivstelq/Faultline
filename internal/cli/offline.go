package cli

import (
	"context"
	"encoding/json"
	"errors"
	"github.com/orivstelq/faultline/internal/execute"
	"github.com/orivstelq/faultline/internal/report"
	"io"
	"strings"
)

const diffHelp = "Usage: faultline diff BASE_REPORT CANDIDATE_REPORT\n"
const summarizeHelp = "Usage: faultline summarize REPORT... [--format json|junit|markdown] (1-32 reports)\n"

func offline(ctx context.Context, command string, args []string, out, diag io.Writer) int {
	help := scenarioHelp(command)
	if len(args) == 1 && (args[0] == "--help" || args[0] == "-h") {
		return write(out, diag, help)
	}
	format := "json"
	if command == "summarize" && len(args) >= 2 && args[len(args)-2] == "--format" {
		format = args[len(args)-1]
		args = args[:len(args)-2]
		if format != "json" && format != "junit" && format != "markdown" {
			write(diag, diag, help)
			return exitUsage
		}
	}
	if len(args) < 1 || len(args) > 32 || command == "diff" && len(args) != 2 {
		write(diag, diag, help)
		return exitUsage
	}
	items := []report.Overview{}
	unknown := []int{}
	var base report.Report
	var result any
	code := 0
	for i, path := range args {
		if path == "" || strings.HasPrefix(path, "-") {
			write(diag, diag, help)
			return exitUsage
		}
		r, err := report.Load(ctx, path)
		if err != nil {
			if ctx.Err() == context.Canceled {
				return 130
			}
			if command == "summarize" && errors.Is(err, report.ErrIncompatible) {
				unknown = append(unknown, i+1)
				continue
			}
			return diagnostic(diag, "invalid, unavailable or incompatible report")
		}
		if command == "diff" {
			if i == 0 {
				base = r
			} else {
				result = report.Compare(base, r)
			}
		} else {
			items = append(items, report.Describe(r))
		}
	}
	if command == "summarize" {
		summary := report.Summarize(items, unknown)
		result = summary
		switch summary.Verdict {
		case execute.Fail:
			code = 3
		case execute.Inconclusive:
			code = 1
		}
	}
	if format != "json" {
		data, err := export(result.(report.Summary), format)
		if err != nil {
			return diagnostic(diag, "could not encode summary")
		}
		if write(out, diag, string(data)) != 0 {
			return exitFailure
		}
		return code
	}
	if json.NewEncoder(out).Encode(result) != nil {
		return diagnostic(diag, "could not write output")
	}
	return code
}
