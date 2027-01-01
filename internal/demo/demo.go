// Package demo serves an isolated, in-memory order-event example.
package demo

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"log"
	"net"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"
)

type Mode string

const (
	Inventory   Mode = "inventory"
	Balanced    Mode = "balanced"
	Compensated Mode = "compensated"
	Oversell    Mode = "oversell"
	Fulfillment Mode = "fulfillment"
	Stalled     Mode = "stalled"
	Buggy       Mode = "buggy"
	Fixed       Mode = "fixed"
	RaceBuggy   Mode = "race-buggy"
	RaceFixed   Mode = "race-fixed"
)

const maxEventIDs = 10_000

type backend struct {
	mu         sync.Mutex
	mode       Mode
	seen       map[string]struct{}
	state      state
	gate       pairGate
	readyAt    time.Time
	effects    [6]uint64
	unexpected uint64
}

type state struct {
	Orders         uint64 `json:"orders"`
	EventsReceived uint64 `json:"events_received"`
}

func NewHandler(mode Mode) http.Handler {
	b := &backend{mode: mode, seen: make(map[string]struct{})}
	mux := http.NewServeMux()
	mux.HandleFunc("POST /order-events", b.deliver)
	mux.HandleFunc("GET /state", b.inspect)
	return mux
}

func (b *backend) deliver(w http.ResponseWriter, r *http.Request) {
	var event struct {
		ID string `json:"event_id"`
	}
	r.Body = http.MaxBytesReader(w, r.Body, 4096)
	defer r.Body.Close()
	decoder := json.NewDecoder(r.Body)
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&event); err != nil ||
		len(event.ID) > 128 || strings.TrimSpace(event.ID) == "" ||
		decoder.Decode(new(json.RawMessage)) != io.EOF {
		http.Error(w, "invalid order event", http.StatusBadRequest)
		return
	}

	status := b.accept(r.Context(), event.ID, r.Header.Get("X-Faultline-Demo-Barrier") == "2")
	w.WriteHeader(status)
}

func (b *backend) accept(ctx context.Context, id string, synchronize bool) int {
	if b.mode == RaceBuggy {
		b.mu.Lock()
		_, duplicate := b.seen[id]
		b.mu.Unlock()

		if synchronize && !b.gate.wait(ctx, id) {
			return http.StatusServiceUnavailable
		}
		b.mu.Lock()
		defer b.mu.Unlock()
		// The earlier lookup can be stale even though both accesses use a lock.
		return b.recordChecked(id, duplicate)
	}
	if b.mode == RaceFixed && synchronize && !b.gate.wait(ctx, id) {
		return http.StatusServiceUnavailable
	}
	return b.record(id)
}

func (b *backend) record(id string) int {
	b.mu.Lock()
	defer b.mu.Unlock()

	if b.mode == Balanced || b.mode == Compensated {
		return b.recordEffects(id)
	}
	if b.mode == Fulfillment && b.readyAt.IsZero() {
		b.readyAt = time.Now().Add(75 * time.Millisecond)
	}
	if b.mode == Buggy || b.mode == Oversell {
		b.state.EventsReceived++
		b.state.Orders++
		return http.StatusCreated
	}
	_, duplicate := b.seen[id]
	return b.recordChecked(id, duplicate)
}

// recordEffects models a compensated duplicate and drop against six public aliases.
// The caller holds the backend lock.
func (b *backend) recordEffects(id string) int {
	b.state.EventsReceived++
	if len(id) != 5 || !strings.HasPrefix(id, "bin-") || id[4] < 'A' || id[4] > 'F' {
		b.unexpected++
		return http.StatusBadRequest
	}
	i := int(id[4] - 'A')
	if b.mode == Compensated && i == 1 || b.effects[i] > 0 && !(b.mode == Compensated && i == 0) {
		return http.StatusOK
	}
	b.effects[i]++
	b.state.Orders++
	return http.StatusCreated
}

func (b *backend) recordChecked(id string, duplicate bool) int {
	_, stored := b.seen[id]
	switch {
	case duplicate:
		b.state.EventsReceived++
		return http.StatusOK
	case !stored && len(b.seen) >= maxEventIDs:
		return http.StatusServiceUnavailable
	default:
		b.seen[id] = struct{}{}
		b.state.EventsReceived++
		b.state.Orders++
		return http.StatusCreated
	}
}

func (b *backend) inspect(w http.ResponseWriter, _ *http.Request) {
	b.mu.Lock()
	snapshot := b.state
	effects, unexpected := b.effects, b.unexpected
	ready := !b.readyAt.IsZero() && !time.Now().Before(b.readyAt)
	b.mu.Unlock()
	w.Header().Set("Content-Type", "application/json")
	encoder := json.NewEncoder(w)
	switch b.mode {
	case Balanced, Compensated:
		encoder.Encode(map[string]any{"remaining": 8 - int64(snapshot.Orders), "reservations": snapshot.Orders, "received": snapshot.EventsReceived, "effects": effects, "unexpected": unexpected})
	case Inventory, Oversell:
		// Eight units on hand. Each accepted reservation consumes one.
		encoder.Encode(map[string]any{"remaining": 8 - int64(snapshot.Orders), "reservations": snapshot.Orders, "received": snapshot.EventsReceived})
	case Fulfillment, Stalled:
		encoder.Encode(map[string]any{"orders": snapshot.Orders, "received": snapshot.EventsReceived, "fulfilled": ready})
	default:
		encoder.Encode(snapshot)
	}
}

// Run binds the demo to IPv4 loopback and gives active requests time to finish
// when the context is canceled.
func Run(ctx context.Context, mode Mode, port int, ready func(string) bool) error {
	listener, err := net.Listen("tcp4", net.JoinHostPort("127.0.0.1", strconv.Itoa(port)))
	if err != nil {
		return errors.New("could not bind demo on loopback")
	}
	defer listener.Close()

	if !ready("http://" + listener.Addr().String()) {
		return errors.New("could not announce demo address")
	}
	server := &http.Server{
		Handler:           NewHandler(mode),
		ReadHeaderTimeout: 2 * time.Second,
		ReadTimeout:       5 * time.Second,
		WriteTimeout:      5 * time.Second,
		IdleTimeout:       10 * time.Second,
		MaxHeaderBytes:    16 * 1024,
		ErrorLog:          log.New(io.Discard, "", 0),
	}
	done := make(chan error, 1)
	go func() { done <- server.Serve(listener) }()
	select {
	case <-done:
		return errors.New("demo server stopped unexpectedly")
	case <-ctx.Done():
		shutdown, cancel := context.WithTimeout(context.Background(), 2*time.Second)
		defer cancel()
		err := server.Shutdown(shutdown)
		if err != nil {
			_ = server.Close()
		}
		<-done
		if err != nil {
			return errors.New("demo graceful shutdown timed out or failed")
		}
		return nil
	}
}
