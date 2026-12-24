#!/usr/bin/env python3
"""Check `status` and `superseded_by` in the frontmatter of docs pages.

    scripts/docs-statuscheck.py            # every page under docs/
    scripts/docs-statuscheck.py FILE...    # the given pages

`status` is one value from the set of the page's `type`; the detail goes in
`status_note`. A superseded page names its successor in `superseded_by`: one
or more Markdown links, relative to the page, separated by commas. Templates
are skipped. Prints `file:line rule message` and exits 1 on a finding.
"""
import os
import re
import sys

DESIGN = {"proposed", "researching", "provisional", "accepted", "implemented",
          "superseded", "withdrawn", "rejected", "deferred", "deprecated"}
SETS = {
    "adr": DESIGN,
    "rfc": DESIGN,
    "research": DESIGN | {"frozen"},
    "runbook": {"active", "inactive", "inert", "gated", "not deployed"},
}
OTHER = {"active", "archived", "not deployed", "as-executed"}
LINK = re.compile(r"\[[^\]]+\]\(([^)\s]+)\)")


def frontmatter(path):
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    if not lines or lines[0] != "---":
        return {}
    out = {}
    for number, line in enumerate(lines[1:], 2):
        if line == "---":
            return out
        key, sep, value = line.partition(": ")
        if sep:
            if len(value) > 1 and value[0] == value[-1] == '"':
                value = value[1:-1].replace('\\"', '"')
            out[key] = (number, value)
    return {}


def check(path):
    meta = frontmatter(path)
    kind = meta.get("type", (0, ""))[1]
    if kind == "template" or os.path.basename(path).lower().startswith("_template"):
        return []
    found = []
    line, status = meta.get("status", (0, None))
    if status is not None:
        allowed = SETS.get(kind, OTHER)
        if status not in allowed:
            found.append(f"{path}:{line} status `{status}` is not one of: "
                         f"{', '.join(sorted(allowed))} (detail goes in status_note)")
    if "replaced_by" in meta:
        found.append(f"{path}:{meta['replaced_by'][0]} status use superseded_by, not replaced_by")
    line, target = meta.get("superseded_by", (0, None))
    if status == "superseded" and target is None:
        found.append(f"{path}:{meta['status'][0]} status superseded page has no superseded_by")
    if target is not None:
        links = LINK.findall(target)
        rest = LINK.sub("", target).replace(",", "").strip()
        if not links or rest:
            found.append(f"{path}:{line} status superseded_by is not a list of Markdown links")
        for link in links:
            where = os.path.normpath(os.path.join(os.path.dirname(path), link.split("#")[0]))
            if not os.path.exists(where):
                found.append(f"{path}:{line} status superseded_by target does not exist: {link}")
    return found


def main(argv):
    files = argv
    if not files:
        files = [os.path.join(d, n) for d, _, names in os.walk("docs") for n in names if n.endswith(".md")]
    found = [f for path in sorted(files) for f in check(path)]
    print("\n".join(found)) if found else None
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
