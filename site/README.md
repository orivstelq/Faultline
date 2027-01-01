# Faultline documentation website

The site builds its documentation pages directly from the repository’s Markdown, including `README.md` and the guides in `docs/`. It copies the original example YAML files and report schema into `site/dist/` alongside the generated HTML, CSS, and local images.

## Build and preview

From the repository root with Python 3.10 or later and the pinned Go toolchain (used to build the browser WebAssembly validator):

```sh
python3 -m venv site/.venv
site/.venv/bin/python -m pip install -r site/requirements.txt
site/.venv/bin/python site/build.py
site/.venv/bin/python site/check.py
site/.venv/bin/python -m http.server 8000 --bind 127.0.0.1 --directory site/dist
```

Open `http://127.0.0.1:8000/`. Build dependencies are separate from the Go module. Navigation and assets use relative URLs so the output can live under a path prefix.

## GitHub Pages

In the canonical `orivstelq/faultline` repository, set **Settings → Pages → Build and deployment → Source** to **GitHub Actions**. In **Settings → Environments → github-pages**, restrict deployment branches to `main`.

The [Pages workflow](../.github/workflows/pages.yml) runs on pushes to `main` or can be run manually from **Actions → Deploy documentation to GitHub Pages** with `main` selected. It builds the site, runs `site/check.py`, and deploys only `site/dist/`. The site deploys only when the documented version is the latest public release and all three archives and SHA256SUMS are available. Dispatch manually from main after verifying a new release. Keep the existing [custom domain](https://faultline.sidbajoji.dev/) and Pages configuration.

To preview the `/faultline/` prefix locally, build and check the site as above, then serve the output from a subdirectory:

```sh
preview=$(mktemp -d)
cp -R site/dist "$preview/faultline"
python3 -m http.server 8000 --bind 127.0.0.1 --directory "$preview"
```

Open `http://127.0.0.1:8000/faultline/`.

## Refresh the homepage demonstration

Use Go 1.25 or later and a free local port 8083. From the repository root:

```sh
work=$(mktemp -d "${TMPDIR:-/tmp}/faultline-site.XXXXXXXX")
work=$(cd "$work" && pwd -P)
python3 site/capture_demo.py "$work/demo"
cp "$work/demo/capture.json" site/demo/capture.json
"$work/demo/faultline" ui --report "$work/demo/race-buggy.json"
```

Open the address printed by the inspector and capture the deliveries view at a 1360 × 480 CSS pixel viewport and 1× scale. Save it to `site/assets/race-buggy.png` in dark mode. Repeat with `race-fixed.json` and save `site/assets/race-fixed.png` in light mode. Use only the freshly captured synthetic demo reports. The raw reports stay in the temporary workspace.

For the workbench views, capture the inventory, oversell, fulfillment and stalled modes using a separate fresh demo instance per report. Save compact JSON with those four basenames in a private directory. Run `node scripts/browser.cjs /path/to/faultline /path/to/reports /path/to/empty/screenshots` with an existing playwright-core and Chromium. Review the six resulting PNGs before copying them to `site/assets/workbench/`. Preserve the RC evidence in docs. On macOS, an isolated CFFIXED_USER_HOME with Library/Application Support/Firefox/Profiles and Library/Caches/Firefox can supply a temporary profile root for the Firefox checks.

The generated static inspector is at `inspector/index.html`. It uses the Go validator and comparator in a WebAssembly worker; report bytes stay local to the browser. The public example is `inspector/index.html#public-example`. The generator copies only explicitly selected synthetic fixtures and the Go runtime shim with its BSD license.

For the RC2 preview, run `scripts/final_browser.py` against the built site and exact candidate CLI. Its optional `--capture` argument captures the actual 1200 × 630 homepage with the failure selected. See the [synthetic fixture provenance](inspector/examples/README.md). Canonical and sitemap URLs describe the existing deployment destination; new candidate pages remain preview-only pending publication.

The v0.3.0 site displays the immutable redacted RC2 fixtures as explicitly labeled prerecorded examples. The stable CLI and browser validator verify those same decisions; the matching hosted consumers independently execute stable-version scenarios. The old v0.2.0 screenshots and CLI capture remain historical evidence.
