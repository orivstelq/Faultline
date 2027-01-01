# Release verification

[Faultline v0.3.0](https://github.com/orivstelq/faultline/releases/tag/v0.3.0) provides [Linux and Windows archives](../README.md#standalone-downloads) and [SHA256SUMS](https://github.com/orivstelq/faultline/releases/download/v0.3.0/SHA256SUMS). macOS installs from source.

The application version comes from [VERSION](../internal/buildinfo/VERSION). The JSON schema and planner versions follow their own compatibility rules.

## Build and verify a candidate

Build from the repository root with the same Go version as [CI](../.github/go-version) and Python 3.12 or later. The output directory must be new.

```sh
go mod verify
python3 scripts/release.py candidate
(cd candidate && shasum -a 256 -c SHA256SUMS)
python3 scripts/smoke.py --archives candidate
```

On Linux, `sha256sum -c SHA256SUMS` verifies the archive checksums; verify the attested release manifest separately. The script builds each target twice in separate output directories using a pure Go build, trimmed paths, a cleared build ID, and disabled VCS stamping. Archive timestamps, entry order, ownership, and permissions are normalized. The script compares both archives before writing their checksums. Independent builds across toolchain or compressor versions can differ.

The manual **Release candidate** workflow runs on private main. It retains five candidate archives and their checksums as an Actions artifact for seven days. Each native smoke job verifies its archive and uses the packaged binary and scenarios to check version, help, seeded planning, and rejection of non-loopback targets. For the public repository, check the native CI matrix on the exact commit and the public archive smoke jobs before approving the draft. Keep targets with missing or failing native evidence out of distribution.

## macOS source installation

Follow the [versioned Go installation](../README.md#macos-source-installation). The public workflow excludes macOS AMD64 and ARM64 archives until Developer ID signing and notarization are available.

## Prepare a public release

The [public release workflow](../.github/workflows/public-release.yml) requires `FAULTLINE_PUBLIC_RELEASE_ENABLED` to be `true` before packaging. Keep it unset between approved releases. Before activating it, configure the `public-release` environment with required reviewers.

Before changing repository visibility, let any running internal candidate workflow finish and ensure all retained artifacts containing macOS binaries have expired or been removed. The internal workflow skips public repositories.

For a new release, dispatch manually on main with the existing public release tag authorized by the workflow and version file. Set `FAULTLINE_PUBLIC_RELEASE_TAG` to that exact authorized tag. The workflow checks the canonical repository, visibility, and that the existing tag resolves to the workflow commit and matches VERSION. It builds Linux amd64, Linux arm64, and Windows amd64 with the candidate build settings, then generates GitHub build provenance attestations for the archives, manifest and checksums. The release job requires successful pinned CI and all five native qualification jobs on the exact main commit, plus the independently derived public-manifest digest. In the reviewer-gated environment it rebuilds twice, checks that digest and attests the resulting files before staging a draft. Review the draft before publishing it manually.

## Verify and use a standalone archive

Download the Linux AMD64 archive and `SHA256SUMS` into the same directory. Use a current GitHub CLI to verify the attestation for each file against the official workflow, annotated v0.3.0 tag’s commit, and GitHub-hosted runners.

```sh
archive=faultline_0.3.0_linux_amd64.tar.gz
workflow=orivstelq/Faultline/.github/workflows/public-release.yml
commit=$(gh api repos/orivstelq/Faultline/commits/v0.3.0 --jq .sha) || exit 1
test -n "$commit" || exit 1
for asset in SHA256SUMS "$archive"; do
  gh attestation verify "$asset" --repo orivstelq/faultline --signer-workflow "$workflow" \
    --source-ref refs/heads/main --source-digest "$commit" --deny-self-hosted-runners || exit 1
done
sha256sum "$archive"
# Compare the digest with the matching line in SHA256SUMS before extracting.
tar -xzf "$archive"
cd faultline_0.3.0_linux_amd64
./faultline version
```

A matching checksum checks integrity against the manifest. The attestation verifies GitHub workflow provenance for the bytes. Repeat builds establish reproducibility. For an internal candidate, use its authenticated Actions artifact and checksum manifest.

On Windows, use the same attestation commands with `faultline_0.3.0_windows_amd64.zip` as the archive, then check the digest and extract in PowerShell.

```powershell
$archive = 'faultline_0.3.0_windows_amd64.zip'
Get-FileHash -Algorithm SHA256 $archive
# Compare the digest with the matching line in SHA256SUMS.
Expand-Archive $archive -DestinationPath .
Set-Location faultline_0.3.0_windows_amd64
.\faultline.exe version
```

The extracted `QUICKSTART.md` uses only files shipped with the archive. Windows binaries are unsigned and may be blocked by application controls. Atomic `--report` publication remains unavailable on Windows. Capture JSON stdout as UTF-8 without a byte order mark in a private directory.

On Unix, `--report` requires an existing safe directory whose path has no symlink components. It publishes only a new file, with mode `0600`, and refuses overwrite. On macOS, use a physical path under `/private/tmp` or another trusted parent instead of the symlinked `/tmp`. A private directory from `mktemp -d`, resolved with `cd "$report_dir" && pwd -P`, works on both macOS and Linux. See the [report contract](reporting.md).

## Preparing a release locally

The stable VERSION is `0.3.0`. Local packaging accepts an optional `-rc.N` suffix. Public mode refuses it. Use a new private output directory and the pinned Go version when qualifying a release. The scripts use only the Python standard library.

```sh
go mod verify
git rev-parse HEAD
uv run --no-project python scripts/release.py candidate
(cd candidate && shasum -a 256 -c SHA256SUMS)
uv run --no-project python scripts/inspect_archives.py candidate
uv run --no-project python scripts/smoke.py --archives candidate
```

Record the revision beside the manifest. The reproducible binaries omit VCS stamping. Inspection verifies normalized members, permissions, data, formats, machine IDs and the entire candidate manifest. Only the matching host archive is executed. The public repository cannot use the private candidate artifact workflow.

### Publication checklist for maintainers

1. Obtain separate authorization for source publication, website work and release actions. Resolve the documentation build version/capture mismatch with genuine new evidence. Review Pages triggers before any main branch change. Set VERSION to the approved stable number, update release documentation and changelog, and review the final source change.
2. Run pinned native CI and advisory checks on the exact source, including Windows local-file policy and the macOS source build. Confirm the canonical repository ID, public visibility, required reviewers on `public-release`, and a clean main revision with all gates green. Verify the release will incur no unauthorized cost.
3. After explicit tag authorization, create and verify the stable tag on that commit. Set the per-release variable `FAULTLINE_PUBLIC_RELEASE_TAG` to that exact tag and `FAULTLINE_PUBLIC_RELEASE_ENABLED` to `true` only for the approved window. Dispatch **Public release** manually from main with that tag.
4. Require repeatable Linux amd64, Linux arm64 and Windows amd64 archives and the new native smoke matrix before attestation. Review the checksums, provenance, repository, workflow commit, tag and environment approval. Keep unofficial macOS candidates private.
5. Review the gated draft and installation commands on supported hosts. Publish only after final approval. Clear both authorization variables. Dispatch the Pages workflow on main only after verifying the public downloads and confirming that the release matches the site version. Preserve checksums and provenance. If checks fail, leave the draft unpublished, close the authorization window and investigate. Never silently retarget a tag or replace historical evidence.
