//go:build unix

package mcp

import (
	"os"
	"syscall"
)

// Root resolves all path components without escaping the trusted directory.
// Nonblocking open plus a handle check avoids FIFO substitution races.
func openRegular(root *os.Root, name string) (*os.File, error) {
	before, err := root.Stat(name)
	if err != nil || !before.Mode().IsRegular() {
		return nil, errPath
	}
	file, err := root.OpenFile(name, os.O_RDONLY|syscall.O_NONBLOCK|syscall.O_NOCTTY, 0)
	if err != nil {
		return nil, errPath
	}
	after, err := file.Stat()
	if err != nil || !after.Mode().IsRegular() || !os.SameFile(before, after) {
		file.Close()
		return nil, errPath
	}
	return file, nil
}
