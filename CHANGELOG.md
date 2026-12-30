# Changelog

## 0.2.0 (2026-12-30)

[Release notes](docs/0.2.0.md)

- Add typed invariants, public identifiers and bounded completion sampling.
- Keep legacy output at v1. Add v2 sample counts and first and last offsets.
- Compare and aggregate reports offline, with JUnit and Markdown exports.
- Inspect paged timelines, assertions, comparisons and exact JSON on loopback.
- Exercise inventory and fulfillment fixtures. Reduce parsing and validation work.
- Require an explicitly authorized stable tag and native archive checks before attestation.

## 0.1.0 (2026-12-01)

[Published release](https://github.com/orivstelq/faultline/releases/tag/v0.1.0)

- Add bounded loopback HTTP scenarios, seeded delivery plans, and typed state verification.
- Add redacted JSON reports, plan inspection and replay, and the embedded local report inspector.
- Require consistent observations in imported reports and reject malformed final HTTP statuses.
- Add native Windows file loading for local regular files on amd64. Native runtime verification remains a release gate. Atomic report publication is Unix-only.
- Add native CI checks, vulnerability scanning, and reproducible release-candidate packaging.
