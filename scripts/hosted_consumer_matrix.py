#!/usr/bin/env python3
"""Check the frozen deterministic matrix on an already qualified hosted executable."""
import argparse
import json
from pathlib import Path
import subprocess

from phase3_matrix import PLAN, compatibility, evaluate, public_negative


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    candidate = work / "isolated install prefix/bin/faultline"
    baseline = work / "baseline"
    adoption = work / "adoption"
    reduction = work / "seeded-reduction"
    evidence = work / "matrix"
    reduction.mkdir()
    evidence.mkdir()
    for fixture in ("compensated", "barrier", "scheduler"):
        for seed in PLAN["before_measurement"]["paired_seeds"]:
            for repeat in range(PLAN["before_measurement"]["seed_repetitions"]):
                result = subprocess.run([candidate, "reduce", "--fixture", fixture, "--seed", str(seed)],
                                        capture_output=True, timeout=30)
                assert result.returncode == 0 or fixture == "scheduler" and result.returncode == 4
                original = json.loads(result.stdout)
                path = reduction / f"reduce-{fixture}-{seed}-{repeat}.json"
                path.write_bytes(result.stdout)
                if original["status"] != "reproduced":
                    continue
                replay = subprocess.run([candidate, "reduce", "--replay", path], capture_output=True, timeout=30)
                assert replay.returncode == 0 or fixture == "scheduler" and replay.returncode == 4
                document = json.loads(replay.stdout)
                (reduction / f"replay-{fixture}-{seed}-{repeat}.json").write_bytes(replay.stdout)
                if replay.returncode == 0:
                    assert document["original"] == original["reduced"]
                    assert document["predicate"] == original["predicate"]
                    assert not document["one_minimal"]
    compatibility(baseline, candidate, work / "baseline-source", evidence)
    public_negative(candidate, adoption, evidence)
    evaluate(adoption, reduction, evidence)
    matrix = json.loads((evidence / "qualification-matrix.json").read_text())
    print("FAULTLINE_MATRIX " + json.dumps({"counts": matrix["counts"], "mismatches": len(matrix["mismatches"]),
                                           "paired_frequency": matrix["paired_frequency"]}), flush=True)


if __name__ == "__main__":
    main()
