#!/usr/bin/env python3
"""Compare the alert expression a runbook quotes with the rule that defines it.

    scripts/docs-alertcheck.py [--list] [--root DIR] [runbook.md ...]

A runbook marks the quoted expression with a `# Alert expr` or
`# The alert expr` comment in a promql block; the query runs to the next blank
line or comment. The alert is the page's H1. The quote must equal the `expr` of
a rule with that name under kubernetes/ once whitespace is collapsed, so a
dropped comparison (`> 0`) or a changed window is a finding.

Prints `<file>:<line> alertexpr <message>` and exits 1 on a finding that is
not in scripts/docs-alertcheck-baseline.txt (known debt, one path per line).
With no files, checks every runbook under docs/observability/runbooks.
`--list` prints every runbook that quotes an expression and its verdict.
`--root DIR` reads rules and runbooks from another tree: the fixtures under
scripts/testdata/, which scripts/docs-check-selftest.sh runs.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if "--root" in sys.argv:
    at = sys.argv.index("--root")
    ROOT = Path(sys.argv[at + 1]).resolve()
    del sys.argv[at:at + 2]
RULES = ROOT / "kubernetes"
BASELINE = ROOT / "scripts" / "docs-alertcheck-baseline.txt"
MARK = re.compile(r"^#\s*(?:The\s+)?[Aa]lert expr\b")


def squash(text: str) -> str:
    """Drop whitespace outside string literals: layout is not part of a query."""
    parts = re.split(r'("(?:[^"\\]|\\.)*")', text)
    return "".join(p if p.startswith('"') else re.sub(r"\s+", "", p) for p in parts)


def rules() -> dict[str, list[tuple[str, str, str]]]:
    """alert name -> [(expr, for, file)], read without a YAML library."""
    found: dict[str, list[tuple[str, str, str]]] = {}
    for path in sorted(RULES.rglob("*.yaml")):
        lines = path.read_text(encoding="utf-8").splitlines()
        i = 0
        while i < len(lines):
            m = re.match(r"^(\s*)- alert:\s*(\S+)\s*$", lines[i])
            if not m:
                i += 1
                continue
            indent, name = len(m.group(1)) + 2, m.group(2).strip("\"'")
            expr, hold = "", ""
            i += 1
            while i < len(lines):
                line = lines[i]
                if line.strip() and len(line) - len(line.lstrip()) < indent:
                    break
                key = re.match(r"^\s{%d}(expr|for):\s*(.*)$" % indent, line)
                if key and key.group(1) == "for":
                    hold = key.group(2).strip("\"' ")
                elif key:
                    value = key.group(2).strip()
                    if value[:1] in "|>":
                        block = []
                        i += 1
                        while i < len(lines) and (
                            not lines[i].strip()
                            or len(lines[i]) - len(lines[i].lstrip()) > indent
                        ):
                            block.append(lines[i])
                            i += 1
                        expr = squash("\n".join(block))
                        continue
                    expr = squash(value.strip("\"'"))
                i += 1
            found.setdefault(name, []).append((expr, hold, str(path.relative_to(ROOT))))
    return found


def quotes(path: Path):
    """Yield (line number, query) for every marked expression on the page."""
    lines = path.read_text(encoding="utf-8").splitlines()
    fence = ""
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence = "" if fence else line.strip()[3:]
            continue
        if fence != "promql" or not MARK.match(line.strip()):
            continue
        query = []
        for nxt in lines[i + 1:]:
            if not nxt.strip() or nxt.lstrip().startswith(("#", "```")):
                break
            query.append(nxt)
        if query:
            yield i + 1, squash("\n".join(query))


def main(argv: list[str]) -> int:
    listing = "--list" in argv
    files = [a for a in argv if not a.startswith("--")]
    pages = [Path(f) for f in files] or sorted(
        (ROOT / "docs/observability/runbooks").rglob("*.md")
    )
    known = rules()
    debt = set(BASELINE.read_text().split()) if BASELINE.exists() else set()
    failed = 0
    for page in pages:
        if not page.is_file() or page.suffix != ".md" or page.name.startswith("_"):
            continue  # _TEMPLATE.md quotes a placeholder
        rel = str(page.resolve().relative_to(ROOT))
        text = page.read_text(encoding="utf-8")
        h1 = re.search(r"^# (.+)$", text, re.M)
        name = h1.group(1).strip() if h1 else page.stem
        for lineno, query in quotes(page):
            defined = known.get(name)
            if not defined:
                verdict = f"no rule named {name} under kubernetes/"
            elif any(query == expr for expr, _, _ in defined):
                verdict = ""
            else:
                verdict = f"quote differs from {defined[0][2]}"
            if listing:
                print(f"{rel}:{lineno} {'ok' if not verdict else verdict}")
            elif verdict:
                level = "alertexpr-debt" if rel in debt else "alertexpr"
                print(f"{rel}:{lineno} {level} {verdict}")
                failed += rel not in debt
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
