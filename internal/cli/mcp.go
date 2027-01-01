package cli

import (
	"context"
	"flag"
	"io"
	"os"

	"github.com/orivstelq/faultline/internal/mcp"
)

const mcpHelp = "Usage: faultline mcp --workspace DIR [--allow-run RELATIVE_SCENARIO ...]\nExperimental local stdio MCP (2025-11-25). Reads reports only unless scenarios are explicitly allowed.\n"

type paths []string

func (p *paths) String() string         { return "" }
func (p *paths) Set(value string) error { *p = append(*p, value); return nil }
func runMCP(ctx context.Context, args []string, out, diag io.Writer) int {
	f := flag.NewFlagSet("mcp", flag.ContinueOnError)
	f.SetOutput(io.Discard)
	var opt mcp.Options
	var approved paths
	f.StringVar(&opt.Workspace, "workspace", "", "")
	f.Var(&approved, "allow-run", "")
	err := f.Parse(args)
	if err == flag.ErrHelp {
		return write(out, diag, mcpHelp)
	}
	if err != nil || f.NArg() != 0 || opt.Workspace == "" {
		write(diag, diag, mcpHelp)
		return exitUsage
	}
	opt.AllowRun = approved
	if err = mcp.Serve(ctx, os.Stdin, out, opt); err != nil {
		if ctx.Err() != nil {
			return 130
		}
		return diagnostic(diag, "MCP session could not complete")
	}
	return 0
}
