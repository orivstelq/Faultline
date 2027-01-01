#!/usr/bin/env python3
"""Verify the released CLI through independent public downloads on native hosts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request

from release import ROOT
from smoke import smoke
from phase1_demo import suite, demo
from hosted_qualification import STABLE_DIGESTS

sys.path.insert(0, str(ROOT / "integrations/action"))
from artifacts import Asset, host_target, manifest_assets
from install import install

VERSION = "0.3.0"


def download_manifest(directory, expected):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "RELEASE-MANIFEST.json"
    url = f"https://github.com/orivstelq/Faultline/releases/download/v{VERSION}/RELEASE-MANIFEST.json"
    with urllib.request.urlopen(url, timeout=20) as response:
        payload = response.read(65537)
    assert len(payload) <= 65536 and hashlib.sha256(payload).hexdigest() == expected
    path.write_bytes(payload)
    data, assets = manifest_assets(path)
    assert data["release"] == VERSION and data["channel"] == "public"
    return assets


def main():
    p = argparse.ArgumentParser()
    p.add_argument("manifest_sha256")
    p.add_argument("work", type=Path)
    args = p.parse_args()
    work = args.work.resolve()
    work.mkdir()
    assets = download_manifest(work, args.manifest_sha256)
    target = host_target()
    prefix = work / "install"
    if target in assets:
        asset = assets[target]
        binary = install(asset, prefix, download=True)
        smoke(binary, VERSION)
        original = hashlib.sha256(binary.read_bytes()).hexdigest()
        install(asset, prefix, download=True)
        assert hashlib.sha256(binary.read_bytes()).hexdigest() == original
        install(Asset("0.2.0", target, STABLE_DIGESTS[target]), prefix, download=True)
        smoke(binary, "0.2.0")
        install(asset, prefix, download=True)
        assert hashlib.sha256(binary.read_bytes()).hexdigest() == original
    else:
        # macOS has no public candidate binary: use the published Go source module.
        prefix.mkdir()
        (prefix / "bin").mkdir()
        binary = prefix / "bin/faultline"
        env = {**os.environ, "GOBIN": str(binary.parent), "GOMODCACHE": str(work / "module-cache"),
               "GOWORK": "off", "GOPROXY": "https://proxy.golang.org", "GOTOOLCHAIN": "local"}
        for release in (VERSION, VERSION, "0.2.0", VERSION):
            subprocess.run(["go", "install", f"github.com/orivstelq/faultline/cmd/faultline@v{release}"],
                           check=True, env=env, timeout=180)
            smoke(binary, release)
    live = work / "live"
    live.mkdir()
    suite(str(binary), live)
    print("FAULTLINE_PUBLIC_NATIVE " + json.dumps({"target": target, "version": VERSION,
          "install": "PASS", "reinstall": "PASS", "rollback": "PASS",
          "gate": [0, 3], "manifest_sha256": args.manifest_sha256}), flush=True)

    if target == "linux/amd64":
        consumer = work / "external-sdk"
        shutil.copytree(ROOT / "examples/sdk-consumer", consumer)
        env = {**os.environ, "GOMODCACHE": str(work / "sdk-cache"),
               "GOWORK": "off", "GOPROXY": "https://proxy.golang.org", "GOTOOLCHAIN": "local"}
        subprocess.run(["go", "mod", "tidy"], cwd=consumer, env=env, check=True, timeout=120)
        subprocess.run(["go", "mod", "verify"], cwd=consumer, env=env, check=True, timeout=120)
        assert "replace " not in (consumer / "go.mod").read_text()
        subprocess.run(["go", "build", "-mod=readonly", "-o", "consumer", "."], cwd=consumer, env=env, check=True, timeout=120)
        for mode, code in (("balanced", 0), ("compensated", 3)):
            with demo(str(binary), mode) as origin:
                scenario = work / (mode + ".yaml")
                scenario.write_text((ROOT / "examples/effects.yaml").read_text().replace("http://127.0.0.1:8086", origin))
                result = subprocess.run([consumer / "consumer", scenario], capture_output=True, timeout=20)
                assert result.returncode == code
                assert json.loads(result.stdout)["exit_code"] == code
        print("FAULTLINE_PUBLIC_SDK_PASS v" + VERSION, flush=True)
        subprocess.run([sys.executable, ROOT / "scripts/final_mcp_sdk.py", binary, work / "mcp"],
                       check=True, timeout=180)
        print("FAULTLINE_PUBLIC_MCP_PASS v" + VERSION, flush=True)


if __name__ == "__main__":
    main()
