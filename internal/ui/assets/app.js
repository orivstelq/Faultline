"use strict";

const byID = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const MAX_BYTES = 2 * 1024 * 1024;
const browserAdapter = window.faultlineBrowser;
const MAX_IMPORT = browserAdapter ? 32 * 1024 * 1024 : MAX_BYTES;
const dash = "—";
let rawJSON = "";
let currentReport;
let currentFilename;
let request;
let selectedMark, baseFile, comparison, currentDecision;
let deliveryPage = 0, diffPage = 0;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function svg(tag, attrs) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
}

function label(code) {
  return code.replaceAll("_", " ");
}

function setResult(id, text, tone) {
  const node = byID(id);
  node.textContent = text;
  node.dataset.tone = tone;
}

function fillList(id, pairs) {
  byID(id).replaceChildren(...pairs.map(([key, value]) => {
    const item = element("div");
    item.append(element("dt", key), element("dd", value));
    return item;
  }));
}

function rows(id, values, render) {
  const fragment = document.createDocumentFragment();
  for (const item of values) fragment.append(render(item));
  byID(id).replaceChildren(fragment);
}

function cell(text, heading = false) {
  const node = element(heading ? "th" : "td", text);
  if (heading) node.scope = "row";
  return node;
}

function statusText(code) {
  const node = element("span", label(code));
  node.dataset.tone = {matched: "good", mismatch: "bad", missing: "warn"}[code] || "neutral";
  return node;
}

// Preserve integers beyond JavaScript's safe number range before parsing the
// validator's canonical JSON. The first alternative consumes strings whole.
function parseReport(text) {
  return JSON.parse(text.replace(/("(?:[^"\\]|\\.)*")|(-?\d{16,})/g,
    (token, quoted) => quoted ? token : JSON.stringify(token)));
}

function timeScale(ns) {
  if (ns < 1000n) return [1n, " ns"];
  if (ns < 1000000n) return [1000n, " µs"];
  if (ns < 1000000000n) return [1000000n, " ms"];
  return [1000000000n, " s"];
}

function timeLabel(value, scale) {
  const ns = BigInt(value);
  const [divisor, unit] = scale || timeScale(ns);
  const rounded = (ns * 100n + divisor / 2n) / divisor;
  const decimal = String(rounded % 100n).padStart(2, "0").replace(/0+$/, "");
  return rounded / 100n + (decimal ? "." + decimal : "") + unit;
}

function timingCell(value) {
  const node = cell(timeLabel(value));
  node.title = value + " ns";
  return node;
}

function renderSummary(report) {
  const {execution_outcome: outcome, verification, counts, plan} = report;
  setResult("execution", outcome, {
    failed: "bad", incomplete: "warn", canceled: "warn",
  }[outcome] || "neutral");
  byID("execution-detail").textContent = label(report.execution_reason);
  setResult("verdict", verification.verdict, {
    PASS: "good", FAIL: "bad", INCONCLUSIVE: "warn", NOT_EVALUATED: "neutral",
  }[verification.verdict]);
  byID("verdict-detail").textContent = label(verification.reason);
  const e = report.evidence;
  byID("identity").textContent = e?.public_scenario || "Run overview";
  byID("versions").textContent = "Report v" + report.schema_version + "   /   Planner v" + report.planner_version;
  const incomplete = outcome !== "completed" || verification.verdict === "INCONCLUSIVE" ||
    counts.assertions.missing || counts.assertions.not_evaluated || e?.state_reason;
  const unknown = !e && verification.reason === "delivery_status_mismatch" && verification.assertions.length;
  const state = outcome === "planned" ? "not evaluated" : incomplete ? "incomplete" :
    verification.verdict === "NOT_EVALUATED" ? "not evaluated" : unknown ? "unknown" : "complete";
  setResult("completeness", state, state === "incomplete" ? "warn" : "neutral");
  fillList("run-meta", [
    ...(e ? [["Samples / GETs", e.samples + " / " + e.attempts]] : []),
    ["Attempts / slots", counts.attempted + " / " + counts.planned],
    ["Headers", counts.headers_received],
    ["Reads complete", counts.reads_completed],
    ["HTTP mismatches", counts.status_mismatches],
    ["Concurrency", plan.concurrency],
    ...(plan.seed ? [["Seed", plan.seed]] : []),
    ["Peak in-flight", counts.attempted ? report.peak_client_in_flight : dash],
    ["Max spread", counts.attempted ? timeLabel(report.max_batch_dispatch_spread_ns) : dash],
    ["Exit code", report.exit_code],
  ]);
}

function intervalDetails(d) {
  return "#" + d.sequence + " · dispatch " + d.dispatch_offset_ns +
    " ns · completion " + d.completion_offset_ns + " ns · duration " + d.duration_ns + " ns";
}

function selectInterval(mark) {
  if (selectedMark) {
    selectedMark.tabIndex = -1;
    selectedMark.setAttribute("aria-pressed", "false");
    selectedMark.closest("tr").classList.remove("selected");
  }
  selectedMark = mark;
  mark.tabIndex = 0;
  mark.setAttribute("aria-pressed", "true");
  mark.closest("tr").classList.add("selected");
  byID("interval").textContent = mark.title;
}

function traceMark(d, end) {
  const mark = element("button", undefined, "trace-mark");
  mark.type = "button";
  mark.title = intervalDetails(d);
  mark.setAttribute("aria-label", mark.title);
  mark.setAttribute("aria-pressed", "false");
  mark.tabIndex = -1;
  if (d.error_code) mark.dataset.tone = "bad";

  const plot = svg("svg", {viewBox: "0 0 1000 16", preserveAspectRatio: "none", "aria-hidden": "true"});
  const line = (attrs) => svg("line", {...attrs, "vector-effect": "non-scaling-stroke"});
  plot.append(line({x1: 4, x2: 996, y1: 8, y2: 8, class: "grid"}));
  const x = (ns) => end === 0n ? 4 : 4 + Number(BigInt(ns) * 992000n / end) / 1000;
  const start = x(d.dispatch_offset_ns);
  const finish = x(d.completion_offset_ns);
  const midpoint = (start + finish) / 2;
  mark.dataset.span = end === 0n ? 0 : Number(d.duration_ns) / Number(end) * .992;
  plot.append(
    line({x1: start, x2: finish, y1: 8, y2: 8, class: "interval"}),
    line({x1: midpoint, x2: midpoint, y1: 4, y2: 12, class: "interval point"}),
  );
  mark.append(plot);
  return mark;
}

function renderDeliveries(report) {
  byID("delivery-count").textContent = report.counts.planned;
  let end = 0n;
  for (const d of report.deliveries) {
    if (d.attempted && BigInt(d.completion_offset_ns) > end) end = BigInt(d.completion_offset_ns);
  }
  byID("axis-start").textContent = report.counts.attempted ? "0 ns" : "";
  byID("axis-end").textContent = end > 0n ? timeLabel(end) : "";
  selectedMark = null;
  const marks = [];
  const filter = byID("delivery-filter").value;
  const sort = byID("delivery-sort").value;
  const list = report.deliveries.filter(d => ({
    all: true, skipped: !d.attempted, read: d.read_complete,
    issues: d.error_code || d.status_check === "mismatch"
  })[filter]);
  if (sort !== "sequence") list.sort((a,b) => Number(b.attempted) - Number(a.attempted) ||
    (sort === "duration_ns" ? Number(BigInt(b.duration_ns) - BigInt(a.duration_ns)) : a[sort] - b[sort]));
  const offset = deliveryPage * 50;
  byID("range").textContent = rangeLabel(offset, list.length);
  byID("back").disabled = !offset;
  byID("next").disabled = offset + 50 >= list.length;
  traceScroll.scrollTop = 0;
  const e = report.evidence;
  byID("samples").hidden = !e?.samples;
  byID("samples").textContent = e?.samples ? "Verification · " + e.samples + " valid · first " + e.first_sample_ns + " ns · last " + e.last_sample_ns + " ns from run start" : "";
  rows("delivery-rows", list.slice(offset,offset+50), (d) => {
    const slot = report.plan.entries[d.sequence-1];
    const row = element("tr", undefined, d.attempted ? "" : "unattempted");
    const trace = cell(d.attempted ? undefined : "Unattempted");
    trace.className = "trace-cell";
    if (d.attempted) {
      const mark = traceMark(d, end);
      const index = marks.push(mark) - 1;
      mark.addEventListener("click", () => selectInterval(mark));
      mark.addEventListener("keydown", (event) => {
        const next = {
          ArrowUp: Math.max(0, index - 1),
          ArrowDown: Math.min(marks.length - 1, index + 1),
          Home: 0, End: marks.length - 1,
        }[event.key];
        if (next === undefined) return;
        event.preventDefault();
        selectInterval(marks[next]);
        marks[next].focus();
      });
      trace.append(mark);
    }

    const check = cell();
    check.append(statusText(d.status_check));
    row.append(
      cell("#" + d.sequence, true),
      trace,
      d.attempted ? timingCell(d.duration_ns) : cell(dash),
      cell(slot.batch), timingCell(slot.delay_ns),
      cell(d.attempted ? d.dispatch_order : dash),
      cell(d.attempted ? d.completion_order : dash),
      cell(d.http_status || (d.attempted ? "Unconfirmed" : dash)),
      cell(d.attempted ? (d.read_complete ? "Complete" : "Incomplete") : dash),
      check,
      cell(d.error_code || dash),
    );
    return row;
  });
  if (marks.length) selectInterval(marks[0]);
  else byID("interval").textContent = "No observed client timing.";
}

const traceScroll = document.querySelector(".trace-scroll");
const traceHint = byID("trace-scroll-hint");
function updateTrace() {
  if (!traceScroll.clientWidth) return;
  const overflow = traceScroll.scrollWidth > traceScroll.clientWidth;
  traceHint.hidden = !overflow;
  if (overflow) traceScroll.setAttribute("aria-describedby", traceHint.id);
  else traceScroll.removeAttribute("aria-describedby");

  const width = traceScroll.querySelector(".trace-mark svg")?.getBoundingClientRect().width;
  if (!width) return;
  for (const mark of traceScroll.querySelectorAll(".trace-mark")) {
    mark.classList.toggle("subpixel", Number(mark.dataset.span) * width < 1);
  }
}

const traceResize = new ResizeObserver(updateTrace);
traceResize.observe(traceScroll);
traceResize.observe(traceScroll.querySelector("table"));

const ASSERTION_PAGE_SIZE = 100;
let assertionPage = 0;

function renderAssertions(verification, counts) {
  const assertions = filteredAssertions();
  byID("assertion-count").textContent = verification.assertions.length;
  byID("assertions-empty").textContent = verification.assertions.length ? "No matching assertions." : "No state assertions.";
  byID("assertions-empty").hidden = assertions.length !== 0;
  byID("assertion-table").hidden = assertions.length === 0;
  byID("assertion-summary").hidden = !assertions.length && !verification.http_status;
  const http = verification.http_status ?
    "Verification HTTP " + verification.http_status + " · Read " + (verification.read_complete ? "complete" : "incomplete") + " · " : "";
  byID("assertion-summary").textContent = http +
    counts.matched + " matched · " + counts.mismatch + " mismatch · " + counts.missing +
    " missing · " + counts.not_evaluated + " not evaluated";
  renderAssertionPage(assertions, 0);
}

function renderAssertionPage(assertions, page) {
  const last = Math.max(0, Math.ceil(assertions.length / ASSERTION_PAGE_SIZE) - 1);
  assertionPage = Math.max(0, Math.min(page, last));
  const start = assertionPage * ASSERTION_PAGE_SIZE;
  const end = Math.min(assertions.length, start + ASSERTION_PAGE_SIZE);
  const table = byID("assertion-table");
  table.scrollTop = 0;
  byID("assertion-pages").hidden = last === 0;
  byID("assertion-range").textContent = end ? (start + 1) + "–" + end + " of " + assertions.length : "";
  byID("assertion-first").disabled = byID("assertion-prev").disabled = assertionPage === 0;
  byID("assertion-last").disabled = byID("assertion-next").disabled = assertionPage === last;
  rows("assertion-rows", assertions.slice(start, end), (assertion) => {
    const row = element("tr");
    const outcome = cell();
    outcome.append(statusText(assertion.outcome));
    const availability = {not_evaluated:"Not evaluated", missing:"Missing"}[assertion.outcome] || "Evaluated";
    const evidence = cell();
    const inspect = element("button",availability);
    inspect.setAttribute("aria-label","Inspect evidence for " + (assertion.public_id || "assertion "+assertion.id));
    inspect.onclick=()=>{byID("section").value="verification";byID("query").value=assertion.public_id ? `"public_id": "${assertion.public_id}"` : `"id": ${assertion.id}`;showTab(byID("tab-raw"));byID("raw-source").focus()};
    evidence.append(inspect);
    row.append(cell("#" + assertion.id, true), cell(assertion.public_id || dash), cell(assertion.operator || dash),
      cell(assertion.role || dash), outcome, evidence);
    return row;
  });
}

for (const [id, getPage] of Object.entries({
  first: () => 0, prev: () => assertionPage - 1, next: () => assertionPage + 1,
  last: (count) => Math.ceil(count / ASSERTION_PAGE_SIZE) - 1,
})) {
  const button = byID("assertion-" + id);
  button.addEventListener("click", () => {
    const items = filteredAssertions();
    renderAssertionPage(items, getPage(items.length));
    if (button.disabled) byID("assertion-" + (assertionPage === 0 ? "next" : "prev")).focus();
  });
}

function renderPlan(report) {
  const {plan} = report;
  const metadata = [
    ["Schema", report.schema_version], ["Planner", report.planner_version], ["Report version", report.faultline_version],
    ["Order", plan.order], ["Delay mode", plan.delay_mode], ["Initial delay", timeLabel(plan.initial_delay_ns)],
    ["Between batches", timeLabel(plan.between_batches_ns)],
  ];
  if (plan.delay_mode === "jitter") metadata.push(["Max jitter", timeLabel(plan.max_jitter_ns)]);
  fillList("plan-meta", metadata);
  rows("plan-rows", plan.entries, (entry) => {
    const row = element("tr");
    row.append(cell("#" + entry.sequence, true), cell(entry.id), cell(entry.batch), timingCell(entry.delay_ns));
    return row;
  });
}

function showReport(text, filename) {
  const renderingStarted = performance.now();
  const report = parseReport(text);
  currentReport = report;
  currentFilename = filename || "Startup report";
  rawJSON = text;
  byID("raw-source").textContent = "";
  byID("plan-rows").replaceChildren();
  byID("compare").hidden = false;
  comparison = null;
  byID("comparison").hidden = true;
  byID("change").textContent = "";
  byID("warnings").textContent = "The open report is the base. Select a second local report.";
  for (const id of ["delivery-sort","delivery-filter","section","result-filter"]) byID(id).selectedIndex = 0;
  byID("find-id").value = byID("query").value = "";
  deliveryPage = 0;
  showTab(byID("tab-deliveries"));
  byID("copy").hidden = false;
  byID("reset").hidden = false;
  const source = byID("source");
  source.textContent = currentFilename;
  source.title = currentFilename;
  source.tabIndex = 0;
  renderSummary(report);
  renderDeliveries(report);
  renderAssertions(report.verification, report.counts.assertions);
  byID("report").hidden = false;
  byID("empty").hidden = true;
  updateTrace();
  performance.measure("faultline-render", {start: renderingStarted, end: performance.now()});
}

function notice(message, kind = "error") {
  const banner = byID("status");
  banner.textContent = kind === "error" && currentReport ?
    message + " Still showing " + currentFilename + "." : message;
  banner.dataset.kind = kind;
  banner.hidden = !message;
}

function pendingRequest() {
  request?.abort();
  const pending = request = new AbortController();
  byID("cancel").hidden = false;
  return pending;
}
function finished(pending) {
  if (request === pending) { byID("cancel").hidden = true; request = null; }
}
function importError(error) {
  return {invalid:"Invalid report.",unsupported:"Unsupported report version.",too_large:"Report exceeds the import limit.",validator_unavailable:"Browser validator unavailable."}[error.message] || "Could not load report.";
}
function showDecision(value,filename) {
  currentDecision = value;
  const d = parseReport(value.text);
  byID("policy-result").hidden = false;
  setResult("policy-status",d.status,{PASS:"good",FAIL:"bad"}[d.status] || "warn");
  byID("policy-comparison").textContent = "Comparison: " + d.comparison;
  byID("policy-reasons").textContent = d.reasons.map(r => [r.scenario,r.side,r.status,label(r.code)].filter(Boolean).join(" · ")).join(" | ");
  byID("policy-json").textContent = value.text;
  byID("policy-export").open = false;
  const members = value.members || [];
  byID("policy-members").replaceChildren(...members.map(member => {
    const button = element("button", member.scenario + " · " + member.side);
    button.onclick = () => { baseFile = new Blob([member.text]); showReport(member.text,member.scenario+" · "+member.side); };
    return button;
  }));
  const first = members.find(item=>item.side==="candidate") || members[0];
  if (first) { baseFile = new Blob([first.text]); showReport(first.text,first.scenario+" · "+first.side); }
  else { currentReport = null; rawJSON = ""; baseFile = null; byID("report").hidden = true; byID("empty").hidden = true; byID("copy").hidden=true; byID("compare").hidden=true; byID("source").textContent=filename; }
  byID("reset").hidden=false;
  const baseline = first && members.find(item=>item.scenario===first.scenario && item.side==="baseline");
  if (baseline && baseline!==first && browserAdapter) {
    const button=element("button","Compare embedded runs");
    button.onclick=async()=>{const pending=pendingRequest();notice("Comparing reports…","progress");try{baseFile=new Blob([baseline.text]);showReport(baseline.text,baseline.scenario+" · baseline");const result=await browserAdapter.compare(baseFile,new Blob([first.text]),pending.signal);if(!pending.signal.aborted){comparison=parseReport(result.text);renderComparison(first.scenario+" · candidate");notice("");}}catch(error){if(!pending.signal.aborted)notice(importError(error))}finally{finished(pending)}};
    byID("policy-members").append(button);
  }
}
async function loadReport(file) {
  if (browserAdapter && !file) return;
  if (file && file.size > MAX_IMPORT) { notice("Report exceeds the import limit."); return; }
  if(byID("public-note"))byID("public-note").hidden=true;
  const pending = pendingRequest();
  const started = performance.now();
  if (file) notice("Validating report…", "progress");
  try {
    const original = file ? new Blob([await file.arrayBuffer()]) : null;
    if (pending.signal.aborted) return;
    let value;
    if (browserAdapter) value = await browserAdapter.validate(original,pending.signal);
    else {
      const response = await fetch(file ? "/api/validate" : "/api/report", file ? {
        method:"POST",headers:{"Content-Type":"application/json"},body:original,signal:pending.signal,
      } : {signal:pending.signal});
      if(response.status===204)return;
      if(!response.ok){notice({400:"Invalid report.",413:"Report exceeds 2 MiB.",422:"Unsupported report version.",503:"Inspector busy. Try again."}[response.status] || "Could not load the report.");return;}
      value={kind:"report",text:await response.text()};
    }
    if (pending.signal.aborted) return;
    if(value.kind==="decision") showDecision(value,file.name);
    else { currentDecision=null; byID("policy-result").hidden=true; byID("policy-json").textContent=""; byID("policy-members").replaceChildren(); baseFile = original; showReport(value.text,file ? file.name : byID("source").dataset.startupName); }
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
    if(pending.signal.aborted)return;
    performance.measure("faultline-open",{start:started,end:performance.now()});
    notice("");
  } catch(error) { if(!pending.signal.aborted) notice(importError(error)); }
  finally { finished(pending); }
}
byID("cancel").onclick=()=>{request?.abort();request=null;byID("cancel").hidden=true;notice("Canceled.","progress")};
byID("reset").onclick=()=>{
  request?.abort();request=null;browserAdapter?.reset();currentReport=null;currentDecision=null;comparison=null;baseFile=null;rawJSON="";sectionText="";
  for(const id of ["report","policy-result","compare","copy","reset","cancel"])byID(id).hidden=true;
  for(const id of ["raw-source","source","policy-json","policy-reasons","policy-members","delivery-rows","assertion-rows","plan-rows","delta","pairs"])byID(id).replaceChildren();
  if(byID("public-note"))byID("public-note").hidden=true;
  byID("source").removeAttribute("title");byID("empty").hidden=false;notice("");byID("choose").focus();
};

byID("choose").addEventListener("click", () => byID("file").click());
byID("file").addEventListener("change", (event) => {
  const [file] = event.target.files;
  if (file) loadReport(file);
  event.target.value = "";
});

const dropTarget = byID("drop-target");
let dragDepth = 0;
function draggingFiles(event) {
  return event.dataTransfer && event.dataTransfer.types.includes("Files");
}
document.addEventListener("dragenter", (event) => {
  if (!draggingFiles(event)) return;
  event.preventDefault();
  dragDepth++;
  dropTarget.hidden = false;
});
document.addEventListener("dragover", (event) => {
  if (!draggingFiles(event)) return;
  event.preventDefault();
  event.dataTransfer.dropEffect = "copy";
});
document.addEventListener("dragleave", () => {
  if (dragDepth > 0 && --dragDepth === 0) dropTarget.hidden = true;
});
document.addEventListener("drop", (event) => {
  if (!draggingFiles(event)) return;
  event.preventDefault();
  dragDepth = 0;
  dropTarget.hidden = true;
  const files = event.dataTransfer.files;
  if (files.length === 1) loadReport(files[0]);
  else if (files.length > 1) notice("Drop one report at a time.");
});

const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
function showTab(tab) {
  if(tab.id==="tab-plan" && !byID("plan-rows").childElementCount) renderPlan(currentReport);
  if(tab.id==="tab-raw") explore();
  for (const item of tabs) {
    const selected = item === tab;
    item.setAttribute("aria-selected", String(selected));
    item.tabIndex = selected ? 0 : -1;
    byID(item.getAttribute("aria-controls")).hidden = !selected;
  }
}
for (const [index, tab] of tabs.entries()) {
  tab.addEventListener("click", () => showTab(tab));
  tab.addEventListener("keydown", (event) => {
    const next = {
      ArrowLeft: (index + tabs.length - 1) % tabs.length,
      ArrowRight: (index + 1) % tabs.length,
      Home: 0, End: tabs.length - 1,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    showTab(tabs[next]);
    tabs[next].focus();
  });
}

byID("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(rawJSON);
    notice("JSON copied.", "success");
  } catch {
    byID("section").selectedIndex=0; byID("query").value="";
    showTab(byID("tab-raw"));
    const source = byID("raw-source");
    source.focus();
    const range = document.createRange();
    range.selectNodeContents(source);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    notice("JSON selected. Use your browser’s copy shortcut.", "progress");
  }
});

function rangeLabel(offset, total) {
  return total ? (offset + 1) + "–" + Math.min(offset + 50,total) + " of " + total : "No results";
}

function filteredAssertions() {
  const query = byID("find-id").value.toLowerCase();
  const result = byID("result-filter").value;
  return currentReport.verification.assertions.filter(a => (!result || result === a.outcome) &&
    (String(a.id).includes(query) || a.public_id?.toLowerCase().includes(query)));
}
for (const id of ["find-id","result-filter"]) byID(id).oninput = () =>
  renderAssertions(currentReport.verification,currentReport.counts.assertions);

function deliveries(page) {
  deliveryPage = page;
  renderDeliveries(currentReport);
  updateTrace();
}
byID("delivery-sort").onchange = byID("delivery-filter").onchange = () => deliveries(0);
byID("back").onclick = () => deliveries(deliveryPage - 1);
byID("next").onclick = () => deliveries(deliveryPage + 1);

function renderPairs(page) {
  diffPage = page;
  const offset = page * 50;
  const pairs = comparison.assertions;
  byID("diff-range").textContent = rangeLabel(offset,pairs.length);
  byID("diff-prev").disabled = !offset;
  byID("diff-next").disabled = offset + 50 >= pairs.length;
  const name = a => a ? "#" + a.id + " " + (a.public_id || dash) : dash;
  const result = a => {
    const td = cell();
    td.append(a ? statusText(a.outcome) : dash);
    return td;
  };
  rows("pairs",pairs.slice(offset,offset+50),p => {
    const row = element("tr");
    row.append(cell(label(p.match),true),cell(name(p.base)),result(p.base),cell(name(p.candidate)),result(p.candidate));
    return row;
  });
}
byID("diff-prev").onclick = () => renderPairs(diffPage - 1);
byID("diff-next").onclick = () => renderPairs(diffPage + 1);

function renderComparison(name) {
  const d = comparison;
  byID("base-name").textContent = "Base · " + currentFilename;
  byID("candidate-name").textContent = "Candidate · " + name;
  setResult("change", label(d.change), {observed_improvement:"good",observed_degradation:"bad"}[d.change] || "warn");
  byID("warnings").textContent = (d.schedule_equal ? "Identical schedule. " : "") + d.warnings.join(" ");
  rows("delta",[
    ["Scenario",o => o.scenario],["Report version",o=>o.schema],
    ["Execution",o=>o.execution],["Verification",o=>o.verdict],["Evidence",o=>o.completeness],
    ["Reason",o=>o.reason || o.evidence?.state_reason || dash],
    ["Attempts / reads",o=>o.counts.attempted + " / " + o.counts.reads_completed],
    ["Samples",o=>o.evidence?.samples],["Last delivery (ns)",o=>o.last_delivery_ns],
    ["Last valid sample (ns)",o=>o.evidence?.last_sample_ns]
  ],([field,get])=>{
    const row=element("tr");
    const a=get(d.base), b=get(d.candidate);
    if(a!==b) row.className="changed";
    row.append(cell(field,true),cell(a??dash),cell(b??dash));
    return row;
  });
  renderPairs(0);
  byID("comparison").hidden=false;
  showTab(byID("tab-diff"));
  byID("tab-diff").focus();
}
byID("compare").onclick = byID("candidate").onclick = () => byID("second").click();
byID("second").onchange = async event => {
  const [file]=event.target.files;
  event.target.value="";
  if (!file) return;
  if(file.size>MAX_BYTES) return notice("Candidate exceeds 2 MiB.");
  const pending=pendingRequest();
  notice("Comparing reports…","progress");
  try {
    let text;
    if(browserAdapter) text=(await browserAdapter.compare(baseFile,file,pending.signal)).text;
    else {
      const res=await fetch("/api/compare",{method:"POST",signal:pending.signal,headers:{"Content-Type":"application/octet-stream","X-Base-Bytes":String(baseFile?.size || 0)},body:new Blob(baseFile ? [baseFile,file] : [file])});
      if(!res.ok)throw Error();text=await res.text();
    }
    if(pending.signal.aborted)return;
    comparison=parseReport(text);renderComparison(file.name);notice("");
  } catch(error) {if(!pending.signal.aborted)notice(browserAdapter ? importError(error) : "Could not compare candidate. Previous evidence retained.");}
  finally {finished(pending);}

};

// The server emits indented, canonical JSON. Slice complete top-level
// members without converting integer tokens through JavaScript Number.
let sectionText="", position=0;
function explore() {
  const key=byID("section").value;
  sectionText=rawJSON;
  if(key){
    const start=rawJSON.indexOf('\n  "' + key + '": ');
    const end=rawJSON.indexOf('\n  ' + (key==="deliveries"?"]":"}"),start);
    sectionText=start<0 || end<0 ? "" : rawJSON.slice(start+key.length+7,end+4);
  }
  byID("copy-section").disabled=!sectionText;
  position=0;
  search();
}
function search() {
  const q=byID("query").value;
  const pre=byID("raw-source");
  let at=q ? sectionText.indexOf(q,position) : -1;
  if(at<0 && position && q) at=sectionText.indexOf(q);
  byID("hits").textContent=!q ? "" : at<0 ? "No match" : "Offset " + at;
  if(at<0) {
    pre.textContent=sectionText || "Section unavailable in this report.";
    pre.scrollTop=0;
    return;
  }
  position=at+q.length;
  const mark=element("mark",q);
  pre.replaceChildren(sectionText.slice(0,at),mark,sectionText.slice(position));
  mark.scrollIntoView({block:"nearest",inline:"nearest"});
}
byID("section").onchange=explore;
byID("query").oninput=()=>{position=0;search()};
byID("query").onkeydown=e=>{if(e.key==="Enter")search()};
byID("find-next").onclick=search;
byID("copy-section").onclick=async()=>{
  try {await navigator.clipboard.writeText(sectionText);notice("Section copied.","success")}
  catch {notice("Clipboard unavailable. Select the JSON to copy it.")}
};
if(browserAdapter){
  const example=byID("public-example");
  if(example)example.onclick=async()=>{
    const pending=pendingRequest();notice("Loading public example…","progress");
    try{
      const [a,b]=await Promise.all(["correct.json","compensated.json"].map(async name=>{const response=await fetch("examples/"+name,{signal:pending.signal});if(!response.ok)throw Error();return response.blob()}));
      const base=await browserAdapter.validate(a,pending.signal);const candidate=await browserAdapter.validate(b,pending.signal);
      const baseText=base.members.find(m=>m.side==="candidate").text,candidateText=candidate.members.find(m=>m.side==="candidate").text;
      const result=await browserAdapter.compare(new Blob([baseText]),new Blob([candidateText]),pending.signal);
      if(pending.signal.aborted)return;
      showDecision(candidate,"Public compensated decision");baseFile=new Blob([baseText]);showReport(baseText,"Correct fixture");comparison=parseReport(result.text);renderComparison("Compensated fixture");byID("public-note").hidden=false;notice("");
    }catch(error){if(!pending.signal.aborted)notice(importError(error))}finally{finished(pending)}
  };
  if(location.hash==="#public-example" && example)example.click();
}else loadReport();
