"""Inspect all archive members and executable formats without running foreign code."""
import argparse
import hashlib
from pathlib import Path
import tarfile
import zipfile

from release import ROOT, ASSETS, CANDIDATE_TARGETS, PUBLIC_TARGETS, version


def architecture(data):
    if data.startswith(b"\xcf\xfa\xed\xfe"):
        return "darwin", {0x1000007: "amd64", 0x100000C: "arm64"}[int.from_bytes(data[4:8], "little")]
    if data.startswith(b"\x7fELF\x02\x01"):
        return "linux", {62: "amd64", 183: "arm64"}[int.from_bytes(data[18:20], "little")]
    if data.startswith(b"MZ"):
        offset = int.from_bytes(data[60:64], "little")
        if data[offset:offset+6] == b"PE\0\0\x64\x86":
            return "windows", "amd64"
    raise ValueError("unexpected executable format")


def inspect(directory, public=False):
    manifest = (directory / "SHA256SUMS").read_text().splitlines()
    expected = []
    for os_name, arch in PUBLIC_TARGETS if public else CANDIDATE_TARGETS:
        base = f"faultline_{version(public)}_{os_name}_{arch}"
        windows = os_name == "windows"
        path = directory / (base + (".zip" if windows else ".tar.gz"))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        expected.append(f"{digest}  {path.name}")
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
                if mode & 0o777 != (0o755 if name == names[0] else 0o644):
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
