"""Validate the generated documentation's local links, fragments and assets."""

from html.parser import HTMLParser
import json
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit

DIST = Path(__file__).resolve().parent / "dist"


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids = set()
        self.duplicates = set()
        self.references = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if not value:
                continue
            if name == "id":
                if value in self.ids:
                    self.duplicates.add(value)
                self.ids.add(value)
            elif name in ("href", "src"):
                self.references.append(value)
            elif name == "srcset":
                for candidate in value.split(","):
                    if candidate.strip():
                        self.references.append(candidate.split()[0])


def check(root):
    pages = {path: Page(path.read_text(encoding="utf-8")) for path in sorted(root.rglob("*.html"))}
    if root / "index.html" not in pages:
        raise SystemExit("Missing generated index.html. Run site/build.py first.")

    errors = []
    checked = set()
    for path, page in pages.items():
        label = path.relative_to(root)
        errors.extend(f"{label}: duplicate id {anchor!r}" for anchor in sorted(page.duplicates))
        for reference in page.references:
            url = urlsplit(reference)
            if url.scheme or url.netloc:
                continue
            target = (path.parent / unquote(url.path)).resolve() if url.path else path
            if not target.is_relative_to(root):
                errors.append(f"{label}: reference escapes the site: {reference}")
                continue
            if target.is_dir():
                target /= "index.html"
            if not target.is_file():
                errors.append(f"{label}: missing file: {reference}")
                continue
            fragment = unquote(url.fragment)
            if fragment and target in pages and fragment not in pages[target].ids:
                errors.append(f"{label}: missing fragment: {reference}")
                continue
            checked.add((target, fragment))

    # The release site must not mix versions or link unofficial targets.
    candidate = (DIST.parents[1] / "internal/buildinfo/VERSION").read_text().strip()
    version = candidate if "-rc." not in candidate else json.loads((DIST.parent / "demo/capture.json").read_text(encoding="utf-8"))["version"]
    release = "https://github.com/orivstelq/faultline/releases"
    expected = {f"{release}/download/v{version}/faultline_{version}_{platform}"
                for platform in ("linux_amd64.tar.gz", "linux_arm64.tar.gz", "windows_amd64.zip")}
    for path, page in pages.items():
        if f"{release}/tag/v{version}" not in page.references:
            errors.append(f"{path.name}: wrong or missing version link")
    installation = root / "docs/installation.html"
    downloads = {ref for ref in pages[installation].references if "/releases/download/" in ref}
    if downloads != expected or f"cmd/faultline@v{version}" not in installation.read_text():
        errors.append("Unexpected download set or source version")
    if f"{release}/download/v{version}/SHA256SUMS" not in pages[root / "docs/release.html"].references:
        errors.append("Missing stable checksum link")
    if candidate != version:
        preview = root / "inspector/index.html"
        if f"{candidate} · candidate" not in preview.read_text(encoding="utf-8"):
            errors.append("Preview does not identify unpublished candidate")
        for page, parsed in pages.items():
            if any(f"/releases/download/v{candidate}/" in ref or f"/releases/tag/v{candidate}" in ref for ref in parsed.references):
                errors.append(f"{page.name}: links an unpublished candidate")
        for name in ("correct", "compensated", "history"):
            example = json.loads((root / "inspector/examples" / f"{name}.json").read_text(encoding="utf-8"))
            if example["runs"][0]["candidate"]["faultline_version"] != candidate:
                errors.append(f"Public example {name} not captured from candidate")
    if candidate == "0.3.0":
        for name in ("correct", "compensated", "history", "sampling"):
            example = json.loads((root / "inspector/examples" / f"{name}.json").read_text(encoding="utf-8"))
            if example["runs"][0]["candidate"]["faultline_version"] != "0.3.0-rc.2":
                errors.append(f"Public prerecorded example {name} lost its capture identity")
        if "captured with v0.3.0-rc.2" not in (root / "index.html").read_text():
            errors.append("Missing public fixture provenance")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Checked {len(pages)} pages and {len(checked)} local destinations.")
    return 0


if __name__ == "__main__":
    sys.exit(check(DIST))
