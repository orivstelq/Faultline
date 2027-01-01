//go:build !unix

package mcp

import "os"

func openRegular(*os.Root, string) (*os.File, error) { return nil, errPath }
