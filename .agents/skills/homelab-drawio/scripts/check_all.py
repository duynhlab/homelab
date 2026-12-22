#!/usr/bin/env python3
"""Check every committed diagram against its IR and the quality gates.

For each docs/architecture/**/*.ir.yaml:
  * the committed .drawio must be exactly what the IR generates (no hand edits,
    no forgotten regeneration);
  * validate.py must report no ERROR;
  * the WARN count must not rise above the diagram's entry in the baseline
    (a diagram missing from the baseline is new and must have none).

The baseline is a ratchet: it records the warnings committed diagrams carry
today, so CI holds the line without forcing every old diagram to --strict.
After reducing warnings, lower the baseline with --update in the same PR.

Usage: check_all.py [--root <repo>] [--update]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import generate  # noqa: E402
import validate  # noqa: E402

BASELINE = "docs/architecture/validate-baseline.json"


def check(root: str) -> tuple[list[str], dict[str, int]]:
    problems, counts = [], {}
    for ir in sorted(glob.glob(os.path.join(root, "docs/architecture/**/*.ir.yaml"), recursive=True)):
        rel = os.path.relpath(ir, root)
        drawio = ir[: -len(".ir.yaml")] + ".drawio"
        try:
            xml = generate.build(generate.load_ir(ir))
        except generate.IRError as exc:
            problems += [f"{rel}: IR error [{rule}] {msg}" for rule, _, msg in exc.problems]
            continue
        try:
            with open(drawio, encoding="utf-8") as fh:
                if fh.read() != xml:
                    problems.append(f"{rel}: the .drawio is stale -- run generate.py on it")
        except FileNotFoundError:
            problems.append(f"{rel}: no .drawio beside it -- run generate.py on it")
            continue
        findings = validate.validate(drawio, ir)
        errors = [f for f in findings if f["severity"] == "ERROR"]
        problems += [f"{rel}: ERROR {f['rule_id']} {','.join(f['objects'])}: {f['message']}" for f in errors]
        counts[os.path.relpath(drawio, root)] = sum(f["severity"] == "WARN" for f in findings)
    return problems, counts


def main() -> int:
    p = argparse.ArgumentParser(description="check every committed diagram")
    p.add_argument("--root", default=os.path.normpath(os.path.join(HERE, "../../../..")), help="repository root")
    p.add_argument("--update", action="store_true", help="rewrite the WARN baseline from the current diagrams")
    a = p.parse_args()
    problems, counts = check(a.root)
    path = os.path.join(a.root, BASELINE)
    if a.update:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(counts, fh, indent=2, sort_keys=True)
            fh.write("\n")
        print(f"wrote {BASELINE} ({len(counts)} diagrams, {sum(counts.values())} warnings)")
    else:
        try:
            with open(path, encoding="utf-8") as fh:
                baseline = json.load(fh)
        except FileNotFoundError:
            baseline = {}
        for f, n in sorted(counts.items()):
            allowed = baseline.get(f, 0)
            if n > allowed:
                problems.append(f"{f}: {n} warning(s), baseline allows {allowed} -- fix them, or run "
                                f"validate.py on it to see which")
            elif n < allowed:
                print(f"note: {f} is down to {n} warning(s) from {allowed}; lower the baseline with --update")
        for f in sorted(set(baseline) - set(counts)):
            print(f"note: {f} is in the baseline but no longer exists; drop it with --update")
    for line in problems:
        print(line)
    print(f"{len(counts)} diagram(s) checked: {'FAIL' if problems else 'pass'}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
