"""Summarize paired Go and Chromium samples, with no external dependencies."""
from collections import defaultdict
from pathlib import Path
import json
import random
from statistics import median
import sys

root = Path(sys.argv[1])
rng = random.Random(42)


def samples(name):
    result = defaultdict(list)
    for line in (root / (name + ".txt")).read_text().splitlines():
        if line.startswith("Benchmark"):
            fields = line.split()
            key = fields[0].split("-")[0].removeprefix("Benchmark").removeprefix("Workbench/")
            result[key].append(tuple(float(fields[i]) for i in (2, 4, 6)))
    return result


base, candidate = samples("base"), samples("candidate")
assert base.keys() == candidate.keys()
print("| Workload | Median ns/op | Paired time change, 95% interval | B/op | Allocations/op |")
print("|---|---:|---:|---:|---:|")
for key in base:
    a, b = base[key], candidate[key]
    assert len(a) == len(b) == 10
    changes = [100 * (y[0] / x[0] - 1) for x, y in zip(a, b)]
    boot = sorted(median(rng.choices(changes, k=10)) for _ in range(10000))
    interval = f"{median(changes):+.1f}% [{boot[249]:+.1f}, {boot[9749]:+.1f}]"
    pairs = [f"{median(x):,.1f} → {median(y):,.1f}" for x, y in zip(zip(*a), zip(*b))]
    print(f"| {key} | {pairs[0]} | {interval} | {pairs[1]} | {pairs[2]} |")

print()
for variant in ("old", "new"):
    path = root / (variant + "-browser.jsonl")
    if not path.exists():
        continue
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(rows) == 24
    warm = [r for i, r in enumerate(rows) if i % 6]
    print(variant, "Chromium warm medians", {k: round(median(r[k] for r in warm), 2)
          for k in ("layout", "frame", "nodes", "heap")})
    rss = [int(line.split()[0]) for line in (root / (variant + "-memory.txt")).read_text().splitlines()
           if "maximum resident set size" in line]
    if rss:
        print(variant, "median peak RSS", median(rss))
