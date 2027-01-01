#!/usr/bin/env python3
"""Generate a local Homebrew formula from one verified release manifest."""
import argparse
from pathlib import Path
import sys
from urllib.parse import quote

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'integrations/action'))
from artifacts import manifest_assets,verify_archive,VerificationError


def generate(manifest,mirror,output):
    data,assets=manifest_assets(manifest);release=data['release']
    lines=['# Local fixture mirror only; do not publish or tap this formula.','class Faultline < Formula','  desc "Bounded loopback business-state verification"','  homepage "https://github.com/orivstelq/faultline"',f'  version "{release}"','  license "Apache-2.0"']
    for system in ('macos','linux'):
        target_os='darwin' if system=='macos' else 'linux'
        available=[(cpu,assets[target_os+'/'+arch]) for cpu,arch in [('arm','arm64'),('intel','amd64')] if target_os+'/'+arch in assets]
        if not available:continue
        lines.append(f'  on_{system} do')
        for cpu,asset in available:
            path=mirror/asset.name;verify_archive(path,asset)
            # Path.as_uri encodes spaces and punctuation. Ruby interpolation is not used.
            lines.extend((f'    on_{cpu} do',f'      url "{path.resolve().as_uri()}"',f'      sha256 "{asset.sha256}"','    end'))
        lines.append('  end')
    lines.extend(('  def install','    bin.install "faultline"','    pkgshare.install "examples", "docs", "licenses"','  end','','  test do','    require "shellwords"','    assert_match "faultline #{version}", shell_output((bin/"faultline").to_s.shellescape + " version")','    system bin/"faultline", "plan", pkgshare/"examples/seeded-delays.yaml"','  end','end',''))
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as f:f.write('\n'.join(lines))
    print('Local-only formula generated from verified archives')


def main():
    p=argparse.ArgumentParser();p.add_argument('manifest',type=Path);p.add_argument('mirror',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    try:generate(a.manifest,a.mirror,a.output)
    except (OSError,ValueError,VerificationError):raise SystemExit('formula generation failed') from None


if __name__=='__main__':main()
