"""Render the Faultline documentation as static HTML."""

from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
import re
import os
import subprocess
from shutil import copyfile
import unicodedata
from urllib.parse import quote, unquote, urlsplit

from markdown_it import MarkdownIt

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
DIST = SITE / "dist"
REPO = "https://github.com/orivstelq/faultline"
CANONICAL = "https://faultline.sidbajoji.dev/"
README = "README.md"
QUICKSTART = "docs/quickstart.md"
CLI = "docs/cli.md"
ARCH = "docs/architecture.md"
REPORT = "docs/reporting.md"
RELEASE = "docs/release.md"

NAVIGATION = {
    "Get started": {
        "installation": "Installation",
        "quickstart": "Quickstart",
        "use-cases": "Use cases",
        "distribution": "Distribution channels",
        "sdk": "Go SDK",
        "mcp": "Experimental MCP",
    },
    "Use cases": {
        "duplicate-webhooks": "Duplicate webhooks and durable effects",
        "committed-history": "Order lifecycle and committed history",
        "required-ci": "Required CI gates",
    },
    "Reference": {
        "scenarios": "Scenario configuration",
        "cli": "CLI commands and flags",
        "scheduling": "Scheduling and concurrency",
        "assertions": "State assertions",
        "reports": "JSON reports",
        "replay": "Deterministic replay",
        "inspector": "Local report inspector",
    },
    "Project": {
        "architecture": "Architecture and limitations",
        "security": "Security",
        "release": "Release verification",
        "contributing": "Contributing",
    },
}
TITLES = {slug: title for group in NAVIGATION.values() for slug, title in group.items()}
EXAMPLES = {
    "inventory.yaml": "Inventory reservations",
    "fulfillment.yaml": "Asynchronous fulfillment",
    "concurrent-duplicate.yaml": "Concurrent duplicates",
    "sequential-race.yaml": "Sequential control",
    "seeded-delays.yaml": "Seeded delays",
    "reordered-events.yaml": "Reordered events",
    "duplicate-buggy.yaml": "Duplicate delivery, buggy backend",
    "duplicate-fixed.yaml": "Duplicate delivery, fixed backend",
}
DOWNLOADS = {
    *[f"examples/{name}" for name in EXAMPLES],
    "docs/report-example.json",
    "docs/gate.md", "docs/team-ci.md", "examples/durable-consumer/README.md",
    "examples/lifecycle-consumer/README.md", "examples/sdk-consumer/README.md",
    "integrations/action/README.md",
    "examples/effects.yaml", "examples/effects-policy.json",
    "docs/report-schema-v1.json",
    "docs/report-schema-v2.json",
    *[f"docs/fixtures/{name}.json" for name in ("inventory", "oversell", "fulfillment", "stalled")],
    "LICENSE",
}


def section(source, heading):
    """Extract a Markdown introduction, a named H2 section, or an entire page."""
    text = (ROOT / source).read_text(encoding="utf-8")
    boundaries = list(re.finditer(r"^## (.+)$", text, re.MULTILINE))
    if heading == "":
        end = boundaries[0].start() if boundaries else len(text)
        return text[text.index("\n") + 1:end]
    if heading is None:
        return text.split("\n", 1)[1]
    for index, match in enumerate(boundaries):
        if match[1] == heading:
            end = boundaries[index + 1].start() if index + 1 < len(boundaries) else len(text)
            return text[match.start():end]
    raise ValueError(f"Missing section in {source}: {heading}")


def slugify(name):
    normalized = unicodedata.normalize("NFKC", name).lower()
    return re.sub(r"[^\w-]", "", re.sub(r"\s+", "-", normalized))


def target(source, fragment):
    pages = {
        README: {"macos-source-installation": "installation", "standalone-downloads": "installation"},
        QUICKSTART: {"": "quickstart"},
        CLI: {"": "cli"},
        ARCH: {
            "scenario-version-1": "scenarios",
            "planning-delivery-and-reporting": "scheduling",
            "verification": "assertions",
            "extended-invariants-and-completion": "assertions",
            "": "architecture",
        },
        REPORT: {
            "replay": "replay",
            "json-reports-and-replay": "replay",
            "inspect-a-report-locally": "inspector",
            "": "reports",
        },
        RELEASE: {"": "release"},
        "docs/standalone-quickstart.md": {"": "standalone"},
        **{f"docs/{name}.md": {"": name} for name in ("use-cases", "distribution", "sdk", "mcp")},
        "SECURITY.md": {"": "security"},
        "CONTRIBUTING.md": {"": "contributing"},
    }
    if source in DOWNLOADS:
        return source
    if source == ARCH and fragment == "local-report-inspector":
        return doc("inspector") + "#inspector-architecture"
    if source in pages:
        page = pages[source].get(fragment, pages[source].get(""))
        if page:
            return doc(page)
    if source == README and not fragment:
        return "index.html"
    if (ROOT / source).is_file():
        return f"{REPO}/blob/main/{quote(source)}"
    raise ValueError(f"Unknown documentation link: {source}")


def relative(page, url):
    parsed = urlsplit(url)
    if parsed.scheme or parsed.netloc:
        return url
    if not parsed.path:
        return url
    destination = posixpath.relpath(parsed.path, posixpath.dirname(page) or ".")
    return destination + (f"#{parsed.fragment}" if parsed.fragment else "")


def markdown(page, source, text):
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    tokens = md.parse(text)
    for index, token in enumerate(tokens):
        if token.type == "heading_open":
            children = tokens[index + 1].children
            token.attrSet("id", slugify("".join(child.content for child in children)))
        if token.type == "table_open":
            token.attrSet("class", "reference-table")
        if token.type == "th_open":
            token.attrSet("scope", "col")
        for child in token.children or []:
            if child.type != "link_open":
                continue
            url = urlsplit(child.attrGet("href"))
            if url.scheme or url.netloc:
                continue
            if not url.path:
                continue
            linked_source = posixpath.normpath(posixpath.join(posixpath.dirname(source), unquote(url.path)))
            destination = target(linked_source, url.fragment)
            if url.fragment and "#" not in destination:
                destination += f"#{url.fragment}"
            child.attrSet("href", relative(page, destination))
            if linked_source in DOWNLOADS and linked_source.startswith("examples/"):
                child.attrSet("download", "")

    fence = md.renderer.rules["fence"]
    md.renderer.rules["fence"] = lambda *args: fence(*args).replace(
        "<pre>", '<pre class="scroll" tabindex="0">', 1
    )
    return md.renderer.render(tokens, md.options, {})


def excerpt(page, source, heading=None):
    text = section(source, heading)
    if source == ARCH and heading == "Local report inspector":
        text = text.replace("## Local report inspector", "## Inspector architecture", 1)
    return markdown(page, source, text)


def doc(slug):
    return f"docs/{slug}.html"


def a(page, href, label, *, current=False, download=False):
    active = ' aria-current="page"' if current else ""
    downloadable = " download" if download else ""
    return f'<a href="{escape(relative(page, href), quote=True)}"{active}{downloadable}>{escape(label)}</a>'


def nav_groups(page, navigation=NAVIGATION, *, heading="p"):
    return "".join(
        f'<div class="nav-group"><{heading}>{escape(label)}</{heading}><ul>'
        + "".join(f'<li>{a(page, doc(slug), title, current=doc(slug) == page)}</li>' for slug, title in group.items())
        + '</ul></div>'
        for label, group in navigation.items()
    )


class SectionHeadings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.headings = []
        self.anchor = None
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag == "h2":
            self.anchor = dict(attrs).get("id")
            self.text = []

    def handle_data(self, data):
        if self.anchor:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == "h2" and self.anchor:
            self.headings.append((self.anchor, "".join(self.text)))
            self.anchor = None


def section_navigation(page, body):
    outline = SectionHeadings()
    outline.feed(body)
    outline.close()
    if len(outline.headings) < 2:
        return ""
    links = "".join(f'<li>{a(page, "#" + anchor, title)}</li>' for anchor, title in outline.headings)
    return f'<nav class="section-nav" aria-label="On this page"><p>On this page</p><ul>{links}</ul></nav>'


def layout(page, title, body, version, *, documentation=False, description="", release_url=None):
    def asset(name):
        return relative(page, f"assets/{name}")

    def brand(name, width, height):
        return (
            f'<picture><source media="(prefers-color-scheme: dark)" srcset="{asset(name + "-light.svg")}">'
            f'<img src="{asset(name + "-dark.svg")}" alt="" width="{width}" height="{height}"></picture>'
        )

    stylesheet = asset("site.css")
    home_current = ' aria-current="page"' if page == "index.html" else ""
    meta = f'  <meta name="description" content="{escape(description, quote=True)}">\n' if description else ""
    canonical = CANONICAL + ("" if page == "index.html" else page)
    social = CANONICAL + ("assets/candidate-social.png" if (ROOT / "internal/buildinfo/VERSION").read_text().strip() == "0.3.0-rc.2" else "assets/workbench/comparison.png")
    meta += f'<link rel="canonical" href="{canonical}">\n'
    meta += f'<meta property="og:title" content="{escape(title, quote=True)} · Faultline">\n'
    meta += f'<meta property="og:image" content="{social}">\n'
    meta += '<meta name="twitter:card" content="summary_large_image">\n'
    if description:
        meta += f'<meta property="og:description" content="{escape(description, quote=True)}">\n'
    if documentation:
        groups = nav_groups(page)
        body = f"""
<div class="docs-layout frame">
  <details class="mobile-nav"><summary>Documentation contents</summary>
    <nav aria-label="Documentation contents">{groups}</nav>
  </details>
  <nav class="side-nav" aria-label="Documentation">{groups}</nav>
  <main id="main" tabindex="-1" class="article">
    <h1>{escape(title)}</h1>
    {section_navigation(page, body)}{body}
  </main>
</div>"""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
{meta}  <title>{escape(title)} · Faultline</title>
  <link rel="icon" type="image/png" sizes="16x16" href="{asset("favicon-16.png")}">
  <link rel="icon" type="image/png" sizes="32x32" href="{asset("favicon-32.png")}">
  <link rel="icon" type="image/svg+xml" href="{asset("favicon.svg")}">
  <link rel="stylesheet" href="{stylesheet}">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="frame header-inner">
    <a class="wordmark" href="{relative(page, 'index.html')}" aria-label="Faultline home"{home_current}>{brand("wordmark", 126, 25)}</a>
    <nav class="global-nav" aria-label="Main">
      {a(page, doc("index"), "Documentation", current=page == doc("index"))}
      {a(page, doc("installation"), "Installation", current=page == doc("installation"))}
      {a(page, REPO, "GitHub")}
    </nav>
    <span class="version">{a(page, release_url, version) if release_url else escape(version)}</span>
  </div>
</header>
{body}
<footer class="site-footer">
  <div class="frame footer-inner">
    {brand("mark", 20, 20)}
    {a(page, "LICENSE", "Apache License 2.0")}
  </div>
</footer>
</body>
</html>
"""


def output(text):
    return f'<pre class="scroll" tabindex="0"><code>{escape(text.rstrip())}</code></pre>'


VIEWS = {
    "comparison": ("Offline comparison", "Three stock checks change from matched to mismatch"),
    "overview": ("Inventory run", "Twelve completed reads and five matching state checks"),
    "timeline": ("Client timeline", "Dispatch-ranked intervals with separate batch delays"),
    "invariants": ("Business invariants", "Typed checks for stock, reservations and deliveries"),
    "explorer": ("Evidence explorer", "Completion role located in the verification JSON"),
}


def workbench():
    figures = []
    for key, (title, description) in VIEWS.items():
        image = f"assets/workbench/{key}.png"
        figures.append(f"""
      <figure class="view-{key}">
        <a href="{image}" aria-label="Open {title.lower()} screenshot">
          <img loading="lazy" src="{image}" alt="{description}">
        </a>
        <figcaption><strong>{title}</strong><span>{description}</span></figcaption>
      </figure>""")
    return "".join(figures)


def home(evidence):
    page = "index.html"
    scenario = evidence["scenario"]
    command = f"./faultline run {scenario}"
    blocks, screenshots = [], []
    for run in evidence["runs"]:
        mode = run["mode"]
        title = "Buggy backend" if mode == "race-buggy" else "Fixed backend"
        status = run["verdict"]
        clip = "\n".join(line for line in run["stdout"].splitlines()
                         if line.partition(" ")[0] in {"execution", "client", "verification"})
        orders = f'{run["orders"]} {"order" if run["orders"] == 1 else "orders"}'
        blocks.append(f"""
      <section class="run" aria-label="{title}">
        <div class="run-heading"><h3>{title}</h3><code>{escape(mode)}</code></div>
        <div class="run-result">
          <span>{run["events"]} events · {orders}</span>
          <span class="result-code"><strong class="{status.lower()}">{status}</strong> · exit {run["exit_code"]}</span>
        </div>
        <pre class="excerpt"><code>{escape(clip)}</code></pre>
        <details class="run-details"><summary>Full CLI output</summary>
          {output(run["stdout"])}
        </details>
      </section>""")
        description = (
            "Faultline inspector showing two overlapping client deliveries and "
            f'a {status} verification verdict for the {title.lower()}.'
        )
        image = f"assets/{mode}.png"
        screenshots.append(f"""
      <figure>
        <img src="{image}" width="1360" height="480" alt="{description}">
        <figcaption>
          <span>{title} · <code>{status}</code></span>
          <a href="{image}" aria-label="View full-size screenshot of the {title.lower()}">View full size</a>
        </figcaption>
      </figure>""")
    return f"""
<main id="main" class="frame home" tabindex="-1">
  <section class="intro">
    <h1>Reliability testing for event-driven backends.</h1>
    <p>Did two successful webhook deliveries create one order or two?
      Faultline schedules bounded deliveries to a literal loopback service and checks the resulting business state.</p>
    <p class="primary-action">{a(page, doc("quickstart"), "Quickstart")}</p>
  </section>

  <section class="demo" aria-labelledby="duplicate-delivery">
    <div class="section-heading">
      <h2 id="duplicate-delivery">Concurrent duplicate delivery</h2>
      {a(page, scenario, "Download scenario YAML", download=True)}
    </div>
    <pre class="command"><code>{escape(command)}</code></pre>
    <div class="comparison">{"".join(blocks)}
    </div>
    <p class="demo-note">Both backends return successful HTTP responses for both deliveries.
      The state assertion checks whether those two deliveries created exactly one order.</p>
  </section>

  <nav class="start-links" aria-label="Getting started">
    {a(page, doc("installation"), "Installation and downloads")}
    {a(page, doc("release"), "Verify checksums and provenance")}
    {a(page, doc("index"), "Technical documentation")}
  </nav>

  <section class="inspector" aria-labelledby="report-inspector">
    <div class="section-heading">
      <h2 id="report-inspector">Local report inspector</h2>
      {a(page, doc("inspector"), "Inspector documentation")}
    </div>
    <p>Inspect the same runs with <code>faultline ui</code>. The timeline shows client dispatch and completion.</p>
    <div class="comparison screenshots">{"".join(screenshots)}
    </div>
  </section>
  <section class="inspector" aria-labelledby="workbench">
    <div class="section-heading">
      <h2 id="workbench">Investigate an inventory regression</h2>
      {a(page, "assets/workbench/mobile.png", "Mobile view")}
    </div>
    <p>Six reservations arrive twice. Both fixtures accept all twelve requests.
      One consumes too much stock. Compare the saved reports to see which state checks changed.</p>
    <pre class="command"><code>faultline diff inventory.json oversell.json
faultline summarize inventory.json oversell.json --format junit</code></pre>
    <nav class="start-links" aria-label="Offline examples">
      {a(page, "docs/fixtures/inventory.json", "Inventory report", download=True)}
      {a(page, "docs/fixtures/oversell.json", "Oversell report", download=True)}
      {a(page, doc("cli")+"#offline-investigation", "JSON, Markdown and JUnit exports")}
    </nav>
    <div class="comparison screenshots workbench">{workbench()}</div>
    <p>Nine typed operators cover scalar comparisons, bounds, presence and array length.
      For asynchronous work, opt into up to eight same-origin observations. Sampling can miss changes between reads.
      The read-only inspector cannot start a scenario.</p>
    <p>{a(page, doc("assertions")+"#extended-invariants-and-completion", "Assertions and completion")}
      · {a(page, doc("reports")+"#version-2-and-migration", "Report compatibility")}</p>
  </section>
  <section class="inspector" aria-labelledby="measurements">
    <div class="section-heading"><h2 id="measurements">Importing 1,000 planned deliveries</h2>
      {a(page, REPO+"/blob/v0.2.0/docs/benchmarks.md", "Method and raw results")}</div>
    <p>In ten alternating pairs on an Apple M2 with Go 1.27.5, median compact report import fell from
      11.67 ms in v0.1.0 to 2.18 ms in the v0.2.0 candidate. Median allocated bytes fell 78.5%.
      Encoding the same large report took about 2.3% longer. These measurements cover local components only.
      Release builds use Go 1.26.12.</p>
  </section>
</main>
"""


def candidate_experience(version):
    fixture_version = "0.3.0-rc.2" if version == "0.3.0" else version
    source = SITE / "inspector/examples"

    def decision(name):
        data = json.loads((source / f"rc2-{name}.json").read_text())
        report = data["runs"][0]["candidate"]
        if report["faultline_version"] != fixture_version:
            raise ValueError("Candidate fixture version mismatch")
        return data, report

    correct, base = decision("correct")
    broken, candidate = decision("compensated")
    history, history_report = decision("history")
    sampling, sampling_report = decision("sampling")
    reduction = json.loads((source / "rc2-reduction.json").read_text())
    assert correct["status"] == sampling["status"] == "PASS"
    assert broken["status"] == history["status"] == "FAIL"
    assert all(report["counts"]["reads_completed"] == 12 for report in (base, candidate))
    for report in (base, candidate):
        assert all(row["outcome"] == "matched" for row in report["verification"]["assertions"][:5])
    mismatches = [row["public_id"] for row in candidate["verification"]["assertions"] if row["outcome"] == "mismatch"]
    assert mismatches == ["effect-A", "effect-B"]
    assert any(row["public_id"] == "history-violations" and row["outcome"] == "mismatch" for row in history_report["verification"]["assertions"])
    assert all(not row["public_id"].startswith("history-") for row in sampling_report["verification"]["assertions"])
    assert reduction["reduced"]["deliveries"] == ["A", "A"] and reduction["one_minimal"]
    return f"""
<section class="intro candidate-intro">
  <h1>12 successful requests. One lost reservation.</h1>
  <p>Six events arrive twice. Both handlers report six reservations and two remaining units. Only a per-effect check catches the compensated failure.</p>
  <div class="candidate-case" id="effect-example">
    <fieldset class="effect-switch"><legend>Recorded synthetic Go demo</legend>
      <input type="radio" name="effect-run" id="correct-run" checked><label for="correct-run">Correct</label>
      <input type="radio" name="effect-run" id="broken-run"><label for="broken-run">Duplicate and drop</label>
      <div class="case-results">
        <dl class="case-totals"><div><dt>Successful HTTP</dt><dd>{base["counts"]["reads_completed"]}</dd></div><div><dt>Reservations</dt><dd>6</dd></div><div><dt>Units remaining</dt><dd>2</dd></div></dl>
        <div class="correct-effects"><p class="pass"><strong>PASS · exit 0</strong></p><p>Event A applied once. Event B applied once. All effect checks match.</p></div>
        <div class="broken-effects"><p class="fail"><strong>FAIL · exit 3</strong></p><p>Event A applied twice. Event B was lost. <code>effect-A</code> and <code>effect-B</code> mismatch.</p></div>
      </div>
    </fieldset>
  </div>
  <nav class="start-links" aria-label="Synthetic evidence">
    <a href="inspector/index.html">Compare in the private browser inspector</a>
    <a href="inspector/examples/correct.json" download>Correct JSON</a>
    <a href="inspector/examples/compensated.json" download>Broken JSON</a>
    <a href="examples/effects.yaml" download>Scenario</a>
    <a href="examples/effects-policy.json" download>Policy</a>
  </nav>
  <p class="demo-note">Prerecorded synthetic reports captured with v{fixture_version} contain check outcomes and redact observed values. The fixture contract defines the exact duplicate and missing effects. No database runs in this browser.</p>
</section>
<section class="demo" id="history-and-reduction">
  <h2>Final state can hide intermediate violations</h2>
  <p>In the recorded SQLite lifecycle example, the compensated final-state sample passes (history unobserved), while committed history fails on <code>history-violations</code>.</p>
  <nav class="start-links" aria-label="History evidence"><a href="inspector/examples/history.json" download>History decision · FAIL</a><a href="inspector/examples/sampling.json" download>Sampling decision · PASS</a><a href="inspector/index.html">Inspect reports offline</a></nav>
  <h2>Reduce an owned failure to two deliveries</h2>
  <p>The barrier fixture preserves the <code>no-double-A</code> failure using two A deliveries and no jitter. This is a separate owned synthetic reproduction.</p>
  <p><a href="inspector/examples/reduction.json" download>Download verified reduction evidence</a></p>
  <pre class="command"><code>faultline reduce --replay reduction.json</code></pre>
  <p><a href="docs/use-cases.html">Explore use cases and standalone consumers</a></p>
</section>
"""


def write(page, html):
    destination = DIST / page
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html, encoding="utf-8")


def build_inspector(version, released):
    rich_example = version in ("0.3.0-rc.2", "0.3.0")
    fixture_version = "0.3.0-rc.2" if rich_example else version
    destination = DIST / "inspector"
    destination.mkdir(parents=True, exist_ok=True)
    shared = ROOT / "internal/ui/assets"
    html = (shared / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="/style.css"', 'href="style.css"').replace('src="/app.js"', 'src="app.js"')
    policy = "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; worker-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'"
    html = html.replace('<script src="app.js" defer>', f'<meta http-equiv="Content-Security-Policy" content="{policy}"><script src="browser.js" defer></script><script src="app.js" defer>')
    html = html.replace('{{FAULTLINE_VERSION}}', escape(version + (' · candidate' if version != released else ''))).replace('{{STARTUP_FILENAME}}', '')
    html = html.replace('Open report</button>', 'Open report or decision</button><button id="public-example">Public example</button>')
    if version != released or rich_example:
        html = html.replace('<button id="public-example">Public example</button>', '<button id="public-example">Public example</button><button id="history-example">History example</button>')
    html = html.replace('<div id="report" hidden>', '<p id="public-note" class="detail-line" hidden>Public prerecorded fixture: both runs have twelve complete HTTP reads. The compensated handler applies A twice and drops B. The report records the two failed per-key checks; actual values are omitted.</p><div id="report" hidden>')
    html = html.replace('Open or drop a local Faultline report to inspect client observations.', 'Open or drop a local report or gate decision. Validation runs in this browser. Reports stay in memory.')
    html = html.replace('</main>', f'<p class="detail-line"><a href="../docs/inspector.html">Inspector guide</a> · <a href="{REPO}/releases/tag/v{released}">Released v{released}</a></p></main>')
    (destination / "index.html").write_text(html, encoding="utf-8")
    for name in ("app.js", "style.css"):
        copyfile(shared / name, destination / name)
    for name in ("browser.js", "worker.js"):
        copyfile(SITE / "inspector" / name, destination / name)
    for name in ("correct.json", "compensated.json"):
        (destination / "examples").mkdir(exist_ok=True)
        source = SITE / "inspector/examples" / (("rc2-" if rich_example else "candidate-" if version != released else "") + name)
        if version != released or rich_example:
            decision = json.loads(source.read_text(encoding="utf-8"))
            if decision["runs"][0]["candidate"]["faultline_version"] != fixture_version:
                raise ValueError("Regenerate the candidate public bundle with the current candidate CLI")
        copyfile(source, destination / "examples" / name)
    if version != released or rich_example:
        history = SITE / "inspector/examples" / ("rc2-history.json" if rich_example else "candidate-history.json")
        decision = json.loads(history.read_text(encoding="utf-8"))
        if decision["runs"][0]["candidate"]["faultline_version"] != fixture_version:
            raise ValueError("Regenerate the candidate history example")
        copyfile(history, destination / "examples/history.json")
        if rich_example:
            for name in ("sampling", "reduction"):
                copyfile(SITE / f"inspector/examples/rc2-{name}.json", destination / f"examples/{name}.json")
    goroot = Path(subprocess.check_output(["go", "env", "GOROOT"], text=True).strip())
    copyfile(goroot / "lib/wasm/wasm_exec.js", destination / "wasm_exec.js")
    license_path = goroot / "LICENSE"
    if not license_path.is_file() and goroot.name == "libexec":
        license_path = goroot.parent / "LICENSE"
    copyfile(license_path, destination / "go-runtime-LICENSE.txt")
    copyfile(ROOT / "licenses/yaml-v3/LICENSE", destination / "yaml-LICENSE.txt")
    copyfile(ROOT / "licenses/yaml-v3/NOTICE", destination / "yaml-NOTICE.txt")
    subprocess.run(["go", "build", "-trimpath", "-buildvcs=false", "-o", str(destination / "validator.wasm"), "./cmd/faultline-browser"], cwd=ROOT, env={**os.environ, "GOOS":"js", "GOARCH":"wasm"}, check=True)


def main():
    evidence = json.loads((SITE / "demo/capture.json").read_text(encoding="utf-8"))
    version = (ROOT / "internal/buildinfo/VERSION").read_text(encoding="utf-8").strip()
    released = version if "-rc." not in version else evidence["version"]
    heading = re.search(rf"^## {re.escape(released)} \(([^)]+)\)$",
                        (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.MULTILINE)
    if not heading or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", heading[1]):
        raise ValueError("The released demo capture must identify a published release")
    if version != released and not re.search(rf"^## {re.escape(version)} \(unpublished candidate\)$", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.MULTILINE):
        raise ValueError("An unpublished candidate needs its own changelog heading")
    release_label = f"v{released}"
    release_url = f"{REPO}/releases/tag/v{released}"

    preview = f'<p class="detail-line">Unpublished v{escape(version)} candidate preview. The released download links remain v{escape(released)}.</p>' if version != released else ""
    homepage = home(evidence)
    if version in ("0.3.0-rc.2", "0.3.0"):
        start = homepage.index('  <section class="intro">')
        end = homepage.index('  <section class="demo"', start)
        homepage = homepage[:start] + candidate_experience(version) + homepage[end:]
    if preview:
        homepage = homepage.replace('<main id="main" class="frame home" tabindex="-1">', '<main id="main" class="frame home" tabindex="-1">' + preview)
    write("index.html", layout("index.html", "Reliability testing for event-driven backends", homepage,
                              release_label, description="Faultline schedules local HTTP deliveries and checks business state.",
                              release_url=release_url))

    descriptions = {
        "use-cases": "Faultline use cases for duplicate webhooks, committed history and required CI.",
        "duplicate-webhooks": "Verify per-event business effects when HTTP webhook successes hide duplicate and missing reservations.",
        "committed-history": "Check scoped, gap-free committed history when a corrected final state conceals an intermediate violation.",
        "required-ci": "Use exact CLI pins, required policy gate exit codes and sanitized evidence in runner-host CI.",
        "distribution": "Verified local installer, runner-host Action, Homebrew fixture and OCI layout.",
        "sdk": "Typed local verification and context cancellation from Go.",
        "mcp": "Experimental local read-only-first MCP inspection and opt-in execution.",
    }
    for name in (*TITLES, "index", "standalone"):
        page = doc(name)
        if name == "index":
            title = "Documentation"
            groups = {label: group for label, group in NAVIGATION.items() if label != "Get started"}
            body = (
                f'<p>Start with {a(page, doc("installation"), "installation")}, then run the concurrent '
                f'duplicate scenario in the {a(page, doc("quickstart"), "quickstart")}.</p>'
                f'<div class="docs-index">{nav_groups(page, groups, heading="h2")}</div>'
            )
        elif name == "standalone":
            title = "Standalone archive quickstart"
            body = excerpt(page, "docs/standalone-quickstart.md")
        else:
            title = TITLES[name]
            body = documentation(name, page, evidence)
        write(page, layout(page, title, preview + body, release_label, documentation=True, description=descriptions.get(name, ""), release_url=release_url))

    build_inspector(version, released)
    pages = ["", *(doc(name) for name in (*TITLES, "index", "standalone")), "inspector/"]
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f'<url><loc>{CANONICAL}{name}</loc></url>' for name in pages) + '</urlset>\n')

    assets = ["site.css", "mark-dark.svg", "mark-light.svg", "wordmark-dark.svg",
              "wordmark-light.svg", "favicon.svg", "favicon-16.png", "favicon-32.png",
              "race-buggy.png", "race-fixed.png"]
    assets.extend(f"workbench/{key}.png" for key in (*VIEWS, "mobile"))
    if version == "0.3.0-rc.2":
        assets.append("candidate-social.png")
    for path in (*DOWNLOADS, *(f"assets/{name}" for name in assets)):
        destination = DIST / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        copyfile((SITE if path.startswith("assets/") else ROOT) / path, destination)


def documentation(name, page, evidence):
    excerpts = {
        **{name: [(f"docs/{name}.md", None)] for name in ("use-cases", "distribution", "sdk", "mcp")},
        "duplicate-webhooks": [("docs/use-cases.md", "Duplicate webhooks and durable effects")],
        "committed-history": [("docs/use-cases.md", "Asynchronous order lifecycle and committed history")],
        "required-ci": [("docs/use-cases.md", "Required CI gates and local investigation")],
        "installation": [(README, "macOS source installation"), (README, "Standalone downloads")],
        "quickstart": [(QUICKSTART, None)],
        "scenarios": [(ARCH, "Scenario version 1")],
        "cli": [(CLI, None)],
        "scheduling": [(ARCH, "Planning, delivery, and reporting")],
        "assertions": [(ARCH, "Verification")],
        "reports": [(REPORT, ""), (REPORT, "JSON schema v1"), (REPORT, "Version 2 and migration"),
                    (REPORT, "Diff and summary JSON version 1")],
        "replay": [(REPORT, "Replay"), (REPORT, "JSON reports and replay")],
        "inspector": [(REPORT, "Inspect a report locally"), (ARCH, "Local report inspector")],
        "architecture": [(ARCH, ""), (ARCH, "Target policy"), (ARCH, "Demo backend")],
        "security": [("SECURITY.md", None)],
        "release": [(RELEASE, ""), (RELEASE, "Verify and use a standalone archive"), (RELEASE, "Build and verify a candidate")],
        "contributing": [("CONTRIBUTING.md", None)],
    }
    body = "".join(excerpt(page, source, heading) for source, heading in excerpts[name])
    if name == "use-cases":
        links = "".join(f'<li>{a(page, doc(slug), title)}</li>' for slug, title in NAVIGATION["Use cases"].items())
        body = f'<ul>{links}</ul>' + body
    if name == "inspector":
        body += f'<p>{a(page,"inspector/index.html","Open static browser inspector")}. Import local reports without a local server or explore the public synthetic example.</p>'
    if name == "cli":
        body = f"<p>Historical CLI capture from v{escape(evidence['version'])}. Current command contracts follow.</p>" + output(evidence["help"]) + body
    if name == "scenarios":
        links = "".join(f'<li>{a(page, f"examples/{file}", label, download=True)}</li>'
                        for file, label in EXAMPLES.items())
        body += f'<h2 id="examples">Example YAML</h2><ul>{links}</ul>'
    return body


if __name__ == "__main__":
    main()
