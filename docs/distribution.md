# Distribution channels (unpublished candidate)

Faultline's approved stable release remains [v0.2.0](https://github.com/orivstelq/faultline/releases/tag/v0.2.0). The candidate's binary manifest, Action, Homebrew formula and OCI images are local engineering artifacts. No candidate release, registry image, Marketplace listing, tap or Go module reference is advertised as published.

## Verified installer

The package builder emits `RELEASE-MANIFEST.json` v1 and `SHA256SUMS` from actual archives. Review the manifest or obtain an independently trusted digest before installation. Select the exact native target (Linux/macOS AMD64 or ARM64, or Windows AMD64). The candidate macOS archives are local-only, linker-ad-hoc development artifacts pending Developer ID signing and notarization.

```sh
python3 integrations/action/install.py --manifest /approved/RELEASE-MANIFEST.json --platform darwin/arm64 --archive /approved/faultline_0.3.0-rc.2_darwin_arm64.tar.gz --prefix /physical/new-prefix
```

Use a new isolated physical prefix, not a system install. Reinstall repeats digest, architecture and version verification before atomic binary replacement. A missing or incorrect archive leaves the selected executable intact. Roll back by repeating installation with the previously verified v0.2.0 manifest/digest and archive for the same native platform. On macOS, v0.2.0 was released as source installation rather than a public standalone archive; use a locally verified source-built v0.2.0 binary with `--version 0.2.0 --sha256 REVIEWED_BINARY_SHA256 --binary /approved/local/faultline`. This never replaces a global executable. The native installer supports a version-pinned stable HTTPS download only with independently reviewed SHA-256; prepublication candidates require explicit local archive/binary input.

## GitHub Action

[Runner-host Action](../integrations/action/README.md) and inert workflow. A trusted job starts and tears down its own consumer, then invokes the pinned CLI on the runner host. Keep actual input policy and credentials private. Copy the dedicated local export with `python3 distribution/export_action.py /new/action-directory`, then verify synchronization with `--check`. GitHub Marketplace public repository root metadata, unique name and terms need separate checks and approval; no external Action repository or tag is implied. The verified gate result remains a required nonzero step on failure or incomplete evidence. Upload the sanitized artifact directory with an always-run pinned step and short retention. Do not suppress required status with `continue-on-error`.

## Homebrew

```sh
python3 distribution/generate_formula.py /approved/RELEASE-MANIFEST.json /approved/archives /new/Formula/faultline.rb
```

This generates a local fixture formula using actual archive checksums for available macOS and Linux targets. Ruby syntax and the formula's declared functional test can be exercised in an isolated native fixture prefix. Actual Homebrew tap installation and publication await an authorized isolated Homebrew environment and verified released assets. Never publish the local `file://` formula. The [Homebrew Formula Cookbook](https://docs.brew.sh/Formula-Cookbook) documents platform-specific declarations and functional tests.

## Containers

```sh
python3 distribution/container.py /approved/RELEASE-MANIFEST.json /approved/archives /new/oci-output
```

The generator verifies exact Linux archives, creates two deterministic scratch OCI image layouts (both architectures), checks content hashes, executable mode, numeric non-root UID/GID 65532 and report-directory ownership, and prepares narrow Docker contexts containing only the verified executable, notices and owned directories. The image has a read-only root by default in the runtime recipe; write evidence into an explicit mounted report directory under the caller's non-root UID. Network delivery remains literal loopback. No privileged containers, mounted Docker socket, relaxed target or registry publication is needed.

On an authorized Linux Docker host, build the exact context without network (`docker build --network=none -t faultline-local /new/oci-output/first/context-amd64`) and run `FAULTLINE_DOCKER_APPROVED=1 distribution/container_smoke.sh faultline-local examples`. The demo starts with `--network none`. The CLI joins that exact container's network namespace, so both see the demo's literal `127.0.0.1`. The script checks pass/fail exit propagation, report ownership/mode, and tears down its own fixture. The local Apple Silicon workstation has no authorized Docker Desktop/runtime execution, so OCI bytes can be built and inspected locally while runtime qualification is a separate gate. See [Docker scratch base images](https://docs.docker.com/build/building/base-images/) and [container networking](https://docs.docker.com/engine/network/).

## Maintenance and release order

Use independently trusted source and manifest pins for the actual platform. After any source change requalify affected bytes. Hosted platform checks, external consumption, Marketplace naming and verified release URLs, container runtime tests, image registry digests, Homebrew tap and publication approvals remain separate. Publish release assets first only after authorized native checks. Verify actual downloads before any dependent integration points at them. If a dependent channel fails, hold its promotion and keep the previous pinned release accessible. Keep private CI evidence in the team's own storage.

## Upstream integration references

The GitHub [Marketplace publishing requirements](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/publish-in-github-marketplace) describe dedicated public repositories and root metadata. The Action follows [metadata syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax), [workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands) and [runner-host service containers](https://docs.github.com/en/actions/tutorials/use-containerized-services/use-docker-service-containers). OCI descriptors and configuration follow the [image manifest](https://specs.opencontainers.org/image-spec/manifest/) and [image configuration](https://specs.opencontainers.org/image-spec/config/) specifications. Module resolution follows [Go module documentation](https://go.dev/ref/mod). The experimental MCP adapter deliberately targets the [2025-11-25 protocol](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports); the [2026-07-28 changes](https://modelcontextprotocol.io/specification/2026-07-28/changelog) require separate client qualification.
