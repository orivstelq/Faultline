// Package mcp implements an experimental, local stdio-only MCP server.
package mcp

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"time"

	"github.com/orivstelq/faultline/internal/buildinfo"
	"github.com/orivstelq/faultline/internal/jsondoc"
	"github.com/orivstelq/faultline/sdk"
)

const ProtocolVersion = "2025-11-25"
const maxMessage = 256 * 1024
const maxRows = 64
const maxRunRequests = 100
const maxSessionRuns = 8
const toolTimeout = 15 * time.Second

var errPath = errors.New("unapproved or nonregular workspace path")

type Options struct {
	Workspace string
	AllowRun  []string
}
type server struct {
	root     *os.Root
	approved map[string]sdk.Scenario
	runs     int
}
type message struct {
	JSONRPC string          `json:"jsonrpc"`
	ID      json.RawMessage `json:"id"`
	Result  any             `json:"result,omitempty"`
	Error   *rpcError       `json:"error,omitempty"`
}
type rpcError struct {
	Code    int    `json:"code"`
	Message string `json:"message"`
}
type toolResult struct {
	Content    []textContent `json:"content"`
	Structured any           `json:"structuredContent,omitempty"`
	IsError    bool          `json:"isError,omitempty"`
}
type textContent struct {
	Type string `json:"type"`
	Text string `json:"text"`
}
type call struct {
	id       json.RawMessage
	cancel   context.CancelFunc
	canceled bool
}
type completed struct {
	id     json.RawMessage
	result toolResult
}

func safePath(name string) bool {
	return name != "" && len(name) <= 240 && filepath.IsLocal(name) && filepath.Clean(name) == name && name != "." && !strings.ContainsAny(name, "\\\x00\r\n")
}
func newServer(opt Options) (*server, error) {
	if runtime.GOOS != "darwin" && runtime.GOOS != "linux" {
		return nil, errors.New("experimental MCP requires a Linux or macOS host")
	}
	if opt.Workspace == "" || len(opt.AllowRun) > maxSessionRuns {
		return nil, errors.New("workspace and at most eight approved scenarios required")
	}
	root, err := os.OpenRoot(opt.Workspace)
	if err != nil {
		return nil, errors.New("could not open workspace root")
	}
	s := &server{root: root, approved: map[string]sdk.Scenario{}}
	for _, name := range opt.AllowRun {
		if _, duplicate := s.approved[name]; duplicate {
			root.Close()
			return nil, errPath
		}
		f, err := s.open(name)
		if err != nil {
			root.Close()
			return nil, errPath
		}
		parsed, err := sdk.ParseScenario(f)
		f.Close()
		if err != nil {
			root.Close()
			return nil, errors.New("approved scenario invalid")
		}
		plan, err := sdk.Plan(parsed)
		if err != nil || plan.Overview().Counts.Planned > maxRunRequests {
			root.Close()
			return nil, errors.New("approved scenario exceeds MCP delivery bound")
		}
		s.approved[name] = parsed
	}
	return s, nil
}
func (s *server) open(name string) (*os.File, error) {
	if !safePath(name) {
		return nil, errPath
	}
	return openRegular(s.root, name)
}
func (s *server) read(ctx context.Context, name string) (sdk.Report, error) {
	f, err := s.open(name)
	if err != nil {
		return sdk.Report{}, err
	}
	defer f.Close()
	return sdk.ReadReport(ctx, f)
}

func result(value any, failed bool) toolResult {
	b, err := json.Marshal(value)
	if err != nil || len(b) > maxMessage/3 {
		return problem("output limit")
	}
	return toolResult{Content: []textContent{{"text", string(b)}}, Structured: value, IsError: failed}
}
func problem(code string) toolResult {
	return toolResult{Content: []textContent{{"text", code}}, Structured: map[string]string{"error": code}, IsError: true}
}
func reportResult(r sdk.Report) any {
	rows := r.Assertions()
	return map[string]any{"overview": r.Overview(), "exit_code": r.ExitCode(), "assertions_total": len(rows), "assertions": rows[:min(len(rows), maxRows)], "execution_reason": r.ExecutionReason()}
}
func argsExact(args map[string]any, keys ...string) bool {
	if len(args) != len(keys) {
		return false
	}
	for _, key := range keys {
		value, ok := args[key].(string)
		if !ok || !safePath(value) {
			return false
		}
	}
	return true
}
func (s *server) invoke(ctx context.Context, name string, args map[string]any) toolResult {
	switch name {
	case "inspect_report":
		if !argsExact(args, "path") {
			return problem("invalid arguments")
		}
		r, err := s.read(ctx, args["path"].(string))
		if err != nil {
			return problem("invalid or inaccessible report")
		}
		return result(reportResult(r), false)
	case "compare_reports":
		if !argsExact(args, "base", "candidate") {
			return problem("invalid arguments")
		}
		a, err := s.read(ctx, args["base"].(string))
		if err != nil {
			return problem("invalid or inaccessible base report")
		}
		b, err := s.read(ctx, args["candidate"].(string))
		if err != nil {
			return problem("invalid or inaccessible candidate report")
		}
		d, err := sdk.Compare(a, b)
		if err != nil {
			return problem("comparison failed")
		}
		total := len(d.Assertions)
		d.Assertions = d.Assertions[:min(total, maxRows)]
		return result(map[string]any{"comparison": d, "assertions_total": total}, false)
	case "run_scenario":
		if !argsExact(args, "path") {
			return problem("invalid arguments")
		}
		scenario, ok := s.approved[args["path"].(string)]
		if !ok {
			return problem("execution not approved")
		}
		if s.runs >= maxSessionRuns {
			return problem("session execution limit")
		}
		s.runs++
		r, err := sdk.Run(ctx, scenario)
		if err != nil {
			return problem("execution canceled or failed before a report")
		}
		return result(reportResult(r), r.ExitCode() != 0 || r.Verdict() != sdk.Pass)
	default:
		return problem("unknown tool")
	}
}
func tool(name, description string, readonly bool, keys ...string) any {
	props := map[string]any{}
	for _, key := range keys {
		props[key] = map[string]any{"type": "string", "maxLength": 240, "description": "Workspace-relative approved file path"}
	}
	return map[string]any{"name": name, "description": description, "inputSchema": map[string]any{"type": "object", "properties": props, "required": keys, "additionalProperties": false}, "annotations": map[string]bool{"readOnlyHint": readonly, "destructiveHint": !readonly, "openWorldHint": !readonly}}
}
func (s *server) tools() []any {
	list := []any{tool("inspect_report", "Validate a local Faultline report and inspect bounded redacted observations.", true, "path"), tool("compare_reports", "Compare two local validated reports; compatibility and verdicts remain explicit.", true, "base", "candidate")}
	if len(s.approved) > 0 {
		list = append(list, tool("run_scenario", "Execute a scenario explicitly approved at server startup against its validated loopback target.", false, "path"))
	}
	return list
}
func idBytes(v any) (json.RawMessage, bool) {
	switch id := v.(type) {
	case string:
		if len(id) > 64 {
			return nil, false
		}
	case json.Number:
		if _, err := strconv.ParseInt(string(id), 10, 64); err != nil {
			return nil, false
		}
	default:
		return nil, false
	}
	b, err := json.Marshal(v)
	return b, err == nil
}
func response(id json.RawMessage, v any) message { return message{JSONRPC: "2.0", ID: id, Result: v} }
func rpcFail(id json.RawMessage, code int, text string) message {
	if id == nil {
		id = json.RawMessage("null")
	}
	return message{JSONRPC: "2.0", ID: id, Error: &rpcError{code, text}}
}
func send(out io.Writer, m message) error {
	data, err := json.Marshal(m)
	if err != nil || len(data) > maxMessage {
		return errors.New("protocol output limit")
	}
	data = append(data, '\n')
	n, err := out.Write(data)
	if err != nil || n != len(data) {
		return errors.New("protocol output failed")
	}
	return nil
}

// Serve uses one bounded worker. On cancellation it stops the engine, joins
// the worker, and discards the canceled response as required by stdio clients.
// EOF ends the session. Only protocol messages are written to out.
func Serve(parent context.Context, in io.Reader, out io.Writer, opt Options) error {
	s, err := newServer(opt)
	if err != nil {
		return err
	}
	defer s.root.Close()
	ctx, stop := context.WithCancel(parent)
	defer stop()
	lines := make(chan []byte)
	scanErr := make(chan error, 1)
	go func() {
		scanner := bufio.NewScanner(in)
		scanner.Buffer(make([]byte, 4096), maxMessage)
		for scanner.Scan() {
			line := append([]byte(nil), scanner.Bytes()...)
			select {
			case lines <- line:
			case <-ctx.Done():
				return
			}
		}
		scanErr <- scanner.Err()
		close(lines)
	}()
	defer func() {
		if closer, ok := in.(io.Closer); ok {
			_ = closer.Close()
		}
	}()
	done := make(chan completed, 1)
	var active *call
	initialized, ready := false, false
	defer func() {
		if active != nil {
			active.cancel()
			<-done
		}
	}()
	for {
		select {
		case <-ctx.Done():
			return ctx.Err()
		case completed := <-done:
			if active != nil {
				active.cancel()
				canceled := active.canceled
				active = nil
				if !canceled {
					if err := send(out, response(completed.id, completed.result)); err != nil {
						return err
					}
				}
			}
		case line, ok := <-lines:
			if !ok {
				if err := <-scanErr; err != nil {
					return errors.New("protocol input limit or read failure")
				}
				return nil
			}
			doc, valid := jsondoc.Parse(ctx, line, 16)
			if !valid {
				if err := send(out, rpcFail(nil, -32700, "Parse error")); err != nil {
					return err
				}
				continue
			}
			m, ok := doc.(map[string]any)
			if !ok || m["jsonrpc"] != "2.0" {
				if err := send(out, rpcFail(nil, -32600, "Invalid Request")); err != nil {
					return err
				}
				continue
			}
			method, ok := m["method"].(string)
			if !ok {
				if err := send(out, rpcFail(nil, -32600, "Invalid Request")); err != nil {
					return err
				}
				continue
			}
			params, _ := m["params"].(map[string]any)
			rawID, hasID := m["id"]
			id, validID := idBytes(rawID)
			if !hasID {
				switch method {
				case "notifications/initialized":
					if initialized {
						ready = true
					}
				case "notifications/cancelled":
					if active != nil {
						cancelID, valid := idBytes(params["requestId"])
						if valid && string(cancelID) == string(active.id) {
							active.canceled = true
							active.cancel()
						}
					}
				}
				continue
			}
			if !validID {
				if err := send(out, rpcFail(nil, -32600, "Invalid Request")); err != nil {
					return err
				}
				continue
			}
			var reply message
			switch method {
			case "initialize":
				protocol, ok := params["protocolVersion"].(string)
				if initialized || !ok || protocol == "" || len(protocol) > 32 {
					reply = rpcFail(id, -32602, "Invalid initialize parameters")
				} else {
					initialized = true
					reply = response(id, map[string]any{"protocolVersion": ProtocolVersion, "capabilities": map[string]any{"tools": map[string]bool{"listChanged": false}}, "serverInfo": map[string]string{"name": "faultline-local", "version": buildinfo.Version()}})
				}
			case "ping":
				reply = response(id, map[string]any{})
			case "tools/list":
				if !ready {
					reply = rpcFail(id, -32600, "Initialize first")
				} else {
					reply = response(id, map[string]any{"tools": s.tools()})
				}
			case "tools/call":
				name, ok := params["name"].(string)
				args, valid := params["arguments"].(map[string]any)
				switch {
				case !ready:
					reply = rpcFail(id, -32600, "Initialize first")
				case !ok || !valid:
					reply = rpcFail(id, -32602, "Invalid tool parameters")
				case active != nil:
					reply = response(id, problem("server busy"))
				default:
					worker, cancel := context.WithTimeout(ctx, toolTimeout)
					active = &call{id: id, cancel: cancel}
					go func() { done <- completed{id, s.invoke(worker, name, args)} }()
					continue
				}
			default:
				reply = rpcFail(id, -32601, "Method not found")
			}
			if err := send(out, reply); err != nil {
				return fmt.Errorf("stdio: %w", err)
			}
		}
	}
}
