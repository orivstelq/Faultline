#!/usr/bin/env python3
"""Verify an explicitly approved archive before extracting only the CLI."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tarfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--pin', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    pin = json.loads(args.pin.read_text())
    version, digest, asset = pin['version'], pin['sha256'], pin['asset']
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-rc\.[0-9]+)?', version) or not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise SystemExit('pin an approved available build and SHA-256 first')
    if asset != args.archive.name or not re.fullmatch(r'faultline_[0-9.\-rc]+_linux_(?:amd64|arm64)\.tar\.gz', asset) or not asset.startswith(f'faultline_{version}_'):
        raise SystemExit('archive name does not match the reviewed pin')
    with args.archive.open('rb') as archive:
        if args.archive.stat().st_size > 64 * 1024 * 1024 or hashlib.file_digest(archive, 'sha256').hexdigest() != digest:
            raise SystemExit('archive checksum mismatch')
        archive.seek(0)
        with tarfile.open(fileobj=archive, mode='r:gz') as package:
            member = None
            for item in package:
                if item.name == asset.removesuffix('.tar.gz') + '/faultline':
                    if member is not None or not item.isfile() or not 0 < item.size <= 64*1024*1024:
                        raise SystemExit('invalid executable archive member')
                    member=item
            if member is None:
                raise SystemExit('executable missing')
            with args.output.open('xb') as output, package.extractfile(member) as binary:
                output.write(binary.read())
    args.output.chmod(0o700)
    result = subprocess.run([args.output.resolve(), 'version'], capture_output=True, text=True, timeout=5)
    if result.returncode or result.stdout.strip() != 'faultline '+version:
        raise SystemExit('executable version mismatch')
    if 'gate-report' not in subprocess.check_output([args.output.resolve(),'help'], text=True, timeout=5):
        raise SystemExit('approved binary lacks Phase 2 commands')


if __name__ == '__main__':
    main()
