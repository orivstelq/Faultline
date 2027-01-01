"""Inspect all archive members and executable formats without running foreign code."""
import argparse
import hashlib
from pathlib import Path
import tarfile
import zipfile
import json
import sys

from release import ROOT, ASSETS, ASSET_MODES, CANDIDATE_TARGETS, PUBLIC_TARGETS, version
sys.path.insert(0,str(ROOT / "integrations/action"))
from artifacts import architecture, manifest_assets


def inspect(directory, public=False):
    manifest = (directory / "SHA256SUMS").read_text().splitlines()
    document, assets = manifest_assets(directory / "RELEASE-MANIFEST.json")
    if document["release"] != version(public) or document["channel"] != ("public" if public else "candidate"):
        raise ValueError("manifest release mismatch")
    expected = []
    for os_name, arch in PUBLIC_TARGETS if public else CANDIDATE_TARGETS:
        base = f"faultline_{version(public)}_{os_name}_{arch}"
        windows = os_name == "windows"
        path = directory / (base + (".zip" if windows else ".tar.gz"))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        expected.append(f"{digest}  {path.name}")
        asset=assets[f"{os_name}/{arch}"]
        if (asset.sha256,asset.size,asset.name)!=(digest,path.stat().st_size,path.name):raise ValueError("manifest asset mismatch")
        with (zipfile.ZipFile(path) if windows else tarfile.open(path)) as archive:
            names = archive.namelist() if windows else archive.getnames()
            exe = "faultline.exe" if windows else "faultline"
            if names != [f"{base}/{name}" for name in (exe, *ASSETS)]:
                raise ValueError("unexpected members")
            for name in names:
                if windows:
                    entry = archive.getinfo(name)
                    mode = entry.external_attr >> 16
                    if mode >> 12 != 8:
                        raise ValueError("unexpected ZIP entry")
                    data = archive.read(name)
                else:
                    entry = archive.getmember(name)
                    if not entry.isfile():
                        raise ValueError("unexpected tar entry")
                    mode = entry.mode
                    data = archive.extractfile(entry).read()
                if mode & 0o777 != (0o755 if name == names[0] else ASSET_MODES.get(name[len(base)+1:], 0o644)):
                    raise ValueError("unexpected permissions")
                if name == names[0]:
                    if architecture(data) != (os_name, arch):
                        raise ValueError("wrong executable")
                elif data != (ROOT / ASSETS[name[len(base)+1:]]).read_bytes():
                    raise ValueError("wrong asset")
        print(path.name, path.stat().st_size, "bytes, members and architecture verified")
    if sorted(expected, key=lambda row: row.split()[1]) != manifest:
        raise ValueError("manifest mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", action="store_true")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    inspect(args.directory, args.public)
