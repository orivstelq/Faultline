# Independent Go module example

Copy these files into a fresh directory. For v0.3.0 after official publication:

```sh
go mod tidy
go build -o consumer .
./consumer /absolute/path/to/reviewed/scenario.yaml
```

For a reviewed prepublication source snapshot the qualification workflow uses a temporary local module replacement. Remove it before verifying public module resolution.

Run against a fresh isolated loopback service. The example preserves Faultline's report exit code. The application can read typed Overview, Assertions, Verdict and structured gate reasons directly.
