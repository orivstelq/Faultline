# Independent Go module example

Copy these files into a fresh directory. Until this candidate is released, use a temporary local module replacement:

```sh
go mod edit -replace github.com/orivstelq/faultline=/absolute/path/to/approved/source-snapshot
go mod tidy
go build -o consumer .
./consumer /absolute/path/to/reviewed/scenario.yaml
```

Run against a fresh isolated loopback service. The example preserves Faultline's report exit code. The application can read the typed `Overview`, `Assertions`, `Verdict` and structured gate reasons directly. The public Go module path is reserved by the existing module declaration; this candidate's version has not been published. Remove the local replacement only after verifying a released module version.
