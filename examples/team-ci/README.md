# Standalone team CI template

Copy this template with `python3 examples/team-ci/copy_template.py /new/consumer-directory` from the Faultline checkout. The resulting directory contains a locked Python fixture, executable runner and workflow example. The template's default service is newly initialized local PostgreSQL. The mapped-service variation accepts only the runner-owned PostgreSQL at `127.0.0.1` and creates a unique database. The runner never resets an existing database.

For the unpublished candidate, from the copied directory:

```sh
FAULTLINE_BINARY=/absolute/path/to/faultline ./run.sh --candidate-mode compensated
```

The required step returns 3. Use a new artifacts directory for every run:

```sh
FAULTLINE_BINARY=/absolute/path/to/faultline ./run.sh --candidate-mode correct --artifacts corrected
```

This returns 0. The runner prepares fresh base and candidate schemas and independent consumer instances on assigned loopback ports. It waits for readiness, then runs the reviewed gate against both scenarios. It retains decisions, redacted reports, Markdown, and JUnit even on non-pass gates. A successful export cannot override the gate status. The fixture inputs and private policy remain in an isolated temporary directory. In the example, candidate and base represent controlled synthetic modes rather than two real application commits. Set the commit IDs only for actual revisions under comparison.

For a pinned available Linux release, copy `pin.example.json` to `pin.json` and fill its version, exact approved archive filename and reviewed SHA-256. Place the matching archive locally and run `FAULTLINE_ARCHIVE=/path/to/archive ./run.sh`. The bootstrap verifies the whole archive before extracting only the bounded regular executable, checks its version and command availability, and refuses existing output. Phase 2 is unpublished; no compatible stable release is asserted here.

Use `faultline.yml.example` as an opt-in runner-host example. Configure a pinned approved PostgreSQL service image, approved uv/Python runner, trusted fixture, policy and CLI pin outside the candidate's control before enabling hosted execution. The example is inert while named `.example`. After copying it into a workflow, its enablement step explicitly fails unless `FAULTLINE_ENABLED` is set. A real application should replace the fixture with two fresh revision-specific isolated application instances, keep the trusted contract and independent state observer, and use literal mapped loopback ports. Collect artifacts in an always-run step and preserve the gate exit code as the required check. A skipped entire workflow does not prove policy success; configure branch protection to require an actual successful gate check once approved.

Provider-neutral recipe:

```sh
set -e
FAULTLINE_BINARY=/approved/local/faultline ./run.sh --candidate-mode compensated
```

A CI provider can run an unconditional artifact collection step after this command. Treat `artifacts/decision.json` as the decision and `artifacts/summary.md` / `junit.xml` as views; runner setup failure or skipped suite produces a separate non-pass runner status. Retain only the redacted artifacts. Use a fresh fixture for every replay.

For your own isolated application, prepare reviewed scenarios for the actual base and candidate origins and invoke `FAULTLINE_BINARY=/approved/local/faultline ./run.sh --policy /private/policy.json`. The runner leaves service lifecycle to your job and preserves the same gate/export status contract.
