# Distribution channels

The [v0.3.0 release](https://github.com/orivstelq/faultline/releases/tag/v0.3.0) provides Linux and Windows archives, checksums and the release manifest. macOS uses the versioned Go source installation. The release, dedicated Action repository, Homebrew tap and container registry links below are public versioned distribution paths.


## Public v0.3.0 integrations

The [dedicated Action release](https://github.com/orivstelq/faultline-action/releases/tag/v0.3.0) can be consumed at its exact immutable commit. For a reviewed Linux AMD64 workflow with a job-owned loopback service and policy:

```yaml
- uses: orivstelq/faultline-action@1782efe3277c7a5d73c6673009c6e5afc4772790
  with:
    version: 0.3.0
    platform: linux/amd64
    sha256: 41471b29ad4f8dd96916fa891b603fc0618b9486f30718eb6c8f4c772fa37919
    policy: ${{ runner.temp }}/reviewed/policy.json
    artifact-dir: faultline-artifacts
```

The [public Homebrew tap](https://github.com/orivstelq/homebrew-faultline) selects verified Linux archive checksums and builds the pinned source release on macOS.

```sh
brew tap orivstelq/faultline
brew install orivstelq/faultline/faultline
faultline version
```

The [public container package](https://github.com/orivstelq/Faultline/pkgs/container/faultline) has Linux AMD64 and ARM64 images. Pin the multi-platform digest when running the local container recipe.

```sh
docker pull ghcr.io/orivstelq/faultline@sha256:5cb1abd40137b1c939972b5db85d3a2d5f72085e39d602ba8cc03873a9040391
```

Use the [Go SDK guide](sdk.md) and [experimental local MCP guide](mcp.md) with the versioned CLI and module. A Marketplace listing requires a separate accepted GitHub Developer Agreement; the dedicated pinned Action works directly.

## Verified installer

The package builder emits `RELEASE-MANIFEST.json` v1 and `SHA256SUMS` from actual archives. Review the manifest or obtain an independently trusted digest before installation. Select the exact published native target (Linux AMD64 or ARM64, or Windows AMD64). macOS qualification archives remain local-only pending Developer ID signing and notarization.

```sh
python3 integrations/action/install.py --manifest /approved/RELEASE-MANIFEST.json --platform linux/arm64 --archive /approved/faultline_0.3.0_linux_arm64.tar.gz --prefix /physical/new-prefix
```

Use a new isolated physical prefix, not a system install. Reinstall repeats digest, architecture and version verification before atomic binary replacement. A missing or incorrect archive leaves the selected executable intact. Roll back by repeating installation with the previously verified v0.2.0 manifest/digest and archive for the same native platform. On macOS, v0.2.0 was released as source installation rather than a public standalone archive; use a locally verified source-built v0.2.0 binary with `--version 0.2.0 --sha256 REVIEWED_BINARY_SHA256 --binary /approved/local/faultline`. This never replaces a global executable. The native installer supports a version-pinned stable HTTPS download only with independently reviewed SHA-256; prepublication candidates require explicit local archive/binary input.

## GitHub Action

[Runner-host Action](../integrations/action/README.md) and inert workflow. A trusted job starts and tears down its own consumer, then invokes the pinned CLI on the runner host. Keep actual input policy and credentials private. Copy the dedicated local export with `python3 distribution/export_action.py /new/action-directory`, then verify synchronization with `--check`. GitHub Marketplace public repository root metadata, unique name and terms need separate checks and approval; no external Action repository or tag is implied. The verified gate result remains a required nonzero step on failure or incomplete evidence. Upload the sanitized artifact directory with an always-run pinned step and short retention. Do not suppress required status with `continue-on-error`.

## Homebrew

```sh
python3 distribution/generate_formula.py /approved/RELEASE-MANIFEST.json /approved/archives /new/Formula/faultline.rb
```

This generates a local fixture formula using actual archive checksums for available macOS and Linux targets. Ruby syntax and the formula's declared functional test can be exercised in an isolated native fixture prefix. Actual macOS fixture installation and functional testing run in isolated native hosted environments. Public macOS installation uses source builds until signed and notarized standalone archives exist. Never publish the local `file://` formula. The [Homebrew Formula Cookbook](https://docs.brew.sh/Formula-Cookbook) documents platform-specific declarations and functional tests.

## Containers

```sh
python3 distribution/container.py /approved/RELEASE-MANIFEST.json /approved/archives /new/oci-output
```

The generator verifies exact Linux archives, creates two deterministic scratch OCI image layouts (both architectures), checks content hashes, executable mode, numeric non-root UID/GID 65532 and report-directory ownership, and prepares narrow Docker contexts containing only the verified executable, notices and owned directories. The image has a read-only root by default in the runtime recipe; write evidence into an explicit mounted report directory under the caller's non-root UID. Network delivery remains literal loopback. No privileged containers, mounted Docker socket, relaxed target or registry publication is needed.

On an authorized Linux Docker host, build the exact context without network (`docker build --network=none -t faultline-local /new/oci-output/first/context-amd64`) and run `FAULTLINE_DOCKER_APPROVED=1 distribution/container_smoke.sh faultline-local examples`. The demo starts with `--network none`. The CLI joins that exact container's network namespace, so both see the demo's literal `127.0.0.1`. The script checks pass/fail exit propagation, report ownership/mode, and tears down its own fixture. The native hosted Linux qualification runs both AMD64 and ARM64 Docker runtime tests in fresh runner environments. See [Docker scratch base images](https://docs.docker.com/build/building/base-images/) and [container networking](https://docs.docker.com/engine/network/).

## Maintenance and release order

Use independently trusted source and manifest pins for the actual platform. After any source change requalify affected bytes. Hosted platform checks, external consumption, Marketplace naming and verified release URLs, container runtime tests, image registry digests, Homebrew tap and publication approvals remain separate. Publish release assets first only after authorized native checks. Verify actual downloads before any dependent integration points at them. If a dependent channel fails, hold its promotion and keep the previous pinned release accessible. Keep private CI evidence in the team's own storage.

## Upstream integration references

The GitHub [Marketplace publishing requirements](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/publish-in-github-marketplace) describe dedicated public repositories and root metadata. The Action follows [metadata syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax), [workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands) and [runner-host service containers](https://docs.github.com/en/actions/tutorials/use-containerized-services/use-docker-service-containers). OCI descriptors and configuration follow the [image manifest](https://specs.opencontainers.org/image-spec/manifest/) and [image configuration](https://specs.opencontainers.org/image-spec/config/) specifications. Module resolution follows [Go module documentation](https://go.dev/ref/mod). The experimental MCP adapter deliberately targets the [2025-11-25 protocol](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports); the [2026-07-28 changes](https://modelcontextprotocol.io/specification/2026-07-28/changelog) require separate client qualification.
