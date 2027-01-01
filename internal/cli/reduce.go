package cli

import (
	"context"
	"encoding/json"
	"flag"
	"io"
	"time"

	"github.com/orivstelq/faultline/internal/reduce"
)

const reduceHelp = "Usage: faultline reduce --fixture compensated|barrier|scheduler [--seed 42] [--trials 32] [--requests 400] [--timeout 20s]\n       faultline reduce --replay RESULT.json [--trials 32] [--requests 400] [--timeout 20s]\n"

func runReduce(ctx context.Context, args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("reduce", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	var opt reduce.Options
	var replay string
	flags.StringVar(&replay, "replay", "", "")
	flags.StringVar(&opt.Fixture, "fixture", "compensated", "")
	flags.Uint64Var(&opt.Seed, "seed", 42, "")
	flags.IntVar(&opt.Trials, "trials", 32, "")
	flags.IntVar(&opt.Requests, "requests", 400, "")
	flags.DurationVar(&opt.Timeout, "timeout", 20*time.Second, "")
	err := flags.Parse(args)
	if err == flag.ErrHelp {
		return write(stdout, stderr, reduceHelp)
	}
	if err != nil || flags.NArg() != 0 || !reduce.Valid(opt) {
		write(stderr, stderr, reduceHelp)
		return exitUsage
	}
	var r reduce.Result
	if replay != "" {
		conflicting := false
		flags.Visit(func(f *flag.Flag) {
			if f.Name == "fixture" || f.Name == "seed" {
				conflicting = true
			}
		})
		if conflicting {
			return diagnostic(stderr, "replay uses the recorded fixture and seed")
		}
		loaded, m, err := reduce.LoadReplay(ctx, replay, opt)
		if err != nil {
			if ctx.Err() != nil {
				return 130
			}
			return diagnostic(stderr, err)
		}
		r = reduce.Replay(ctx, loaded, m)
	} else {
		r = reduce.Run(ctx, opt)
	}
	if json.NewEncoder(stdout).Encode(r) != nil {
		return exitFailure
	}
	if ctx.Err() != nil {
		return 130
	}
	if r.Status != "reproduced" {
		return 4
	}
	return 0
}
