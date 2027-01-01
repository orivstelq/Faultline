#!/usr/bin/env python3
"""Qualify one matching standard runner using clean source roots and verified archives."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

from release import ROOT, version
from smoke import archive_smoke, smoke
from phase1_demo import suite

sys.path.insert(0, str(ROOT / "integrations/action"))
from artifacts import Asset, VerificationError, host_target, manifest_assets, verify_archive
from install import install

BASELINE = "f0ccdd8118853dd10cd375397067eab32081496c"
STABLE_DIGESTS = {
    "linux/amd64": "d6f1334483f2cbbb8f220ef27e21ffa302ee2acf3dedf8f5a9faba7629618d9b",
    "linux/arm64": "60966549b8a021e0710342e91f79c14e2795f6d29b6ecd502eb60d1c7cb6d5de",
    "windows/amd64": "dfb97b42fdcb55b9cafce5748f27ddbaa58d75e3a432d0f4cf65659dbceee7d7",
}


def snapshot(ref, destination):
    destination.mkdir()
    with subprocess.Popen(["git", "archive", ref], cwd=ROOT, stdout=subprocess.PIPE) as process:
        with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
            archive.extractall(destination, filter="data")
        if process.wait(timeout=30):
            raise RuntimeError("clean source snapshot failed")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def refused(operation):
    try:
        operation()
    except (VerificationError, OSError):
        return
    raise AssertionError("invalid artifact unexpectedly installed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target")
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    assert host_target() == args.target, "runner architecture mismatch"
    work = args.work.resolve()
    work.mkdir()
    first, second, baseline_source = (work / name for name in ("source-a", "source-b", "baseline-source"))
    snapshot("HEAD", first)
    snapshot("HEAD", second)
    snapshot(BASELINE, baseline_source)
    archives = work / "archives"
    subprocess.run([sys.executable, first / "scripts/release.py", archives, "--second-source", second],
                   check=True, timeout=900)
    subprocess.run([sys.executable, first / "scripts/inspect_archives.py", archives],
                   check=True, timeout=60)
    archive_smoke(archives, version())

    _, assets = manifest_assets(archives / "RELEASE-MANIFEST.json")
    asset = assets[args.target]
    archive = archives / asset.name
    prefix = work / "isolated install prefix"
    executable = install(asset, prefix, archive=archive)
    native_bytes = verify_archive(archive, asset)
    assert executable.read_bytes() == native_bytes
    smoke(executable, asset.release)
    assert install(asset, prefix, archive=archive) == executable
    refused(lambda: install(asset, prefix, archive=work / asset.name))
    refused(lambda: install(Asset(asset.release, asset.target, "0" * 64), prefix, archive=archive))
    refused(lambda: install(Asset("0.2.0", asset.target, digest(executable)), prefix, binary=executable))
    assert executable.read_bytes() == native_bytes

    # The audited stable source is the rollback input on macOS, where the
    # previous release did not distribute standalone archives.
    baseline = work / ("baseline.exe" if args.target.startswith("windows/") else "baseline")
    env = {**os.environ, "CGO_ENABLED": "0", "GOFLAGS": "", "GOEXPERIMENT": "", "GOTOOLCHAIN": "local"}
    subprocess.run(["go", "build", "-mod=readonly", "-trimpath", "-buildvcs=false",
                    "-ldflags=-s -w -buildid=", "-o", str(baseline), "./cmd/faultline"],
                   cwd=baseline_source, env=env, check=True, timeout=180)
    if args.target in STABLE_DIGESTS:
        rollback = Asset("0.2.0", args.target, STABLE_DIGESTS[args.target])
        install(rollback, prefix, download=True)
        rollback_kind = "verified published archive"
    else:
        rollback = Asset("0.2.0", args.target, digest(baseline))
        install(rollback, prefix, binary=baseline)
        rollback_kind = "audited source build"
    smoke(executable, "0.2.0")
    install(asset, prefix, archive=archive)
    assert executable.read_bytes() == native_bytes
    smoke(executable, asset.release)

    live = work / "native-live"
    live.mkdir()
    suite(str(executable), live)

    result = {"target": args.target, "archive_sha256": asset.sha256,
              "manifest_sha256": digest(archives / "RELEASE-MANIFEST.json"),
              "binary_sha256": digest(executable), "rollback": rollback_kind,
              "qualifications": ["reproducible", "archive verification", "native smoke", "install",
                                 "reinstall", "missing/wrong checksum/version refusal", "rollback", "restore", "both synthetic gate outcomes"],
              "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()}
    (work / "native-summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print("FAULTLINE_NATIVE " + json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
