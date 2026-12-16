#!/usr/bin/env python3
"""export.py -- reproducible SVG/PNG export for a homelab .drawio source.

Wraps the Draw.io CLI with the flags this repo needs, so an export is the same
whoever runs it:

  * --embed-svg-fonts false  -- Draw.io embeds the full font as base64 by
    default (>1 MB); the house font is web-safe Helvetica, so nothing is lost
  * -b 10 border, and a size budget per SVG (500 KB) and per PNG (400 KB) --
    the PNG is the file GitHub actually downloads on every README view, so it
    is the one worth keeping honest
  * --page-index is 1-BASED in this CLI: a multi-page file is looped 1..N, and
    exporting 0 silently repeats page 1
  * a trailing newline is appended to each SVG (Draw.io omits it)
  * flowAnimation keyframe ids are normalised: Draw.io mints a fresh random one
    on every export, so an animated diagram produced a different SVG every run
  * the PNG is reduced to a 256-colour palette, undithered (Pillow, else
    ImageMagick). A flat-colour diagram loses nothing visible and the file
    shrinks ~3x -- which is what lets a tall top-down diagram stay inside the
    budget at the README width. --no-quantize keeps the 24-bit file.

Prints the Draw.io version so a diff that looks like noise can be traced to a
different build. SVG is the default; add --png for the one raster GitHub needs.

Usage: export.py <src.drawio> [--out-dir DIR] [--png] [--budget-kb 500]
                  [--png-budget-kb 400] [--png-width 1536] [--png-dir DIR]
                  [--no-quantize]
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

from _common import INSTALL_HINTS, drawio_command, find_drawio

SVG_OPTS = ["-x", "-f", "svg", "-b", "10", "--embed-svg-fonts", "false"]


def page_count(src: str) -> int:
    try:
        with open(src, encoding="utf-8") as fh:
            root = ET.fromstring(fh.read())
    except (OSError, ET.ParseError):
        return 1
    n = len(root.findall("diagram"))
    return n if n else 1


# Draw.io mints a random keyframe id per export for flowAnimation edges, e.g.
# `ge-flow-animation-IwqhiStrplj6VKUFyiaf`. It appears twice -- the @keyframes
# definition and the animation: reference -- and changes every run, so the SVG
# of any animated diagram never matched its committed copy. Renumbering by order
# of appearance keeps the animation working and the export reproducible.
_FLOW_ID = re.compile(r"ge-flow-animation-[A-Za-z0-9_-]+")


def _stabilise_flow_ids(path: str) -> None:
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    seen: dict[str, str] = {}

    def repl(m: "re.Match[str]") -> str:
        return seen.setdefault(m.group(0), f"ge-flow-animation-{len(seen) + 1}")

    new = _FLOW_ID.sub(repl, text)
    if new != text:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(new)


# A sequence view tells its story in step order. sequence.py marks each message
# that takes part with `step=<n>` and leaves it a plain line, so the PNG shows
# calls solid and returns dashed. After the SVG export every marked message
# gets a turn: one slot in a shared cycle during which its line and step badge
# are drawn heavier. A reader who prefers reduced motion gets a still picture.
_CELL = re.compile(r"<mxCell\b[^>]*>")
_STEP = re.compile(r"[\";]step=(\d+);")
STEP_SECONDS = 0.9


def step_ids(drawio_xml: str) -> list[str]:
    """Ids of the messages that take a turn, in step order ([] for a top-down diagram)."""
    found = []
    for cell in _CELL.findall(drawio_xml):
        m, cid = _STEP.search(cell), re.search(r'\bid="([^"]*)"', cell)
        if m and cid and 'edge="1"' in cell:
            found.append((int(m.group(1)), cid.group(1)))
    return [cid for _, cid in sorted(found)]


def stagger_steps(svg: str, ids: list[str]) -> str:
    """Add the CSS that gives each message in `ids` its slot, by `data-cell-id`."""
    head = re.search(r"<svg\b[^>]*>", svg)
    if not ids or not head:
        return svg
    total, slot = len(ids) * STEP_SECONDS, 100 / len(ids)
    css = [f"@keyframes homelab-seq-step{{0%,{slot:.2f}%{{stroke-width:2.5px}}"
           f"{min(slot + 0.1, 100):.2f}%,100%{{stroke-width:1px}}}}"]
    for i, cid in enumerate(ids):
        delay = total - i * STEP_SECONDS
        css.append(f'g[data-cell-id="{cid}"] path,g[data-cell-id="step-{cid}"] ellipse'
                   f"{{animation:{total:g}s linear -{delay:g}s infinite homelab-seq-step}}")
    css.append("@media (prefers-reduced-motion: reduce){path,ellipse{animation:none !important}}")
    return svg[:head.end()] + "<style>" + "".join(css) + "</style>" + svg[head.end():]


def _stagger_file(svg_path: str, src: str) -> None:
    with open(src, encoding="utf-8") as fh:
        ids = step_ids(fh.read())
    if not ids:
        return
    with open(svg_path, encoding="utf-8") as fh:
        text = fh.read()
    with open(svg_path, "w", encoding="utf-8") as fh:
        fh.write(stagger_steps(text, ids))


def _append_newline(path: str) -> None:
    if not os.path.exists(path):
        return
    with open(path, "rb") as fh:
        data = fh.read()
    if data and not data.endswith(b"\n"):
        with open(path, "ab") as fh:
            fh.write(b"\n")


def quantize_png(path: str) -> str:
    """Rewrite `path` as a 256-colour palette PNG; returns the tool used, or ''."""
    try:
        from PIL import Image
    except ImportError:
        Image = None
    if Image is not None:
        with Image.open(path) as im:
            q = im.convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT,
                                           dither=Image.Dither.NONE)
        q.save(path, optimize=True)
        return "pillow"
    magick = shutil.which("magick") or shutil.which("convert")
    if magick:
        subprocess.run([magick, path, "+dither", "-colors", "256", f"PNG8:{path}"], check=True, timeout=120)
        return os.path.basename(magick)
    return ""


def _run(drawio: str, args: list[str]) -> None:
    try:
        proc = subprocess.run([*drawio_command(drawio), *args], capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        raise SystemExit(f"drawio export timed out after 300s ({' '.join(args)})")
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout + proc.stderr)
        raise SystemExit(f"drawio export failed ({' '.join(args)})")


def main() -> int:
    p = argparse.ArgumentParser(description="homelab-drawio export")
    p.add_argument("src")
    p.add_argument("--out-dir", default=None, help="output directory (default: alongside src)")
    p.add_argument("--png", action="store_true", help="also export page 1 to PNG")
    p.add_argument("--budget-kb", type=int, default=500, help="per-SVG size budget in KB (default 500)")
    p.add_argument("--png-budget-kb", type=int, default=400, help="per-PNG size budget in KB (default 400)")
    p.add_argument("--png-dir", default=None,
                   help="directory for the PNG (default: same as --out-dir). The repo convention "
                        "is the SVG beside the source and the PNG under img/, which needs both")
    p.add_argument("--png-width", type=int, default=1536,
                   help="PNG width in px (default 1536: ~1.7x the 920px README display width, and "
                        "the widest that fits the 400 KB budget for a full-platform diagram). "
                        "--width beats -s because it is absolute -- a scale factor makes the "
                        "output depend on the page size, so a bigger canvas silently means a bigger file")
    p.add_argument("--no-quantize", action="store_true",
                   help="keep the 24-bit PNG instead of the 256-colour palette one")
    args = p.parse_args()

    drawio = find_drawio()
    if not drawio:
        raise SystemExit(f"drawio not found -- run doctor.py; {INSTALL_HINTS['drawio']}")

    src = os.path.abspath(args.src)
    if not os.path.isfile(src):
        raise SystemExit(f"no such file: {src}")
    out_dir = os.path.abspath(args.out_dir) if args.out_dir else os.path.dirname(src)
    os.makedirs(out_dir, exist_ok=True)
    name = os.path.basename(src)[:-7] if src.endswith(".drawio") else os.path.basename(src)

    ver = subprocess.run([*drawio_command(drawio), "--version"], capture_output=True, text=True, timeout=60)
    print(f"drawio {ver.stdout.strip() or ver.stderr.strip() or '(unknown version)'}")

    pages = page_count(src)
    produced: list[str] = []
    if pages == 1:
        out = os.path.join(out_dir, f"{name}.svg")
        _run(drawio, [*SVG_OPTS, "-o", out, src])
        _stabilise_flow_ids(out)
        _stagger_file(out, src)
        _append_newline(out)
        produced.append(out)
    else:
        for i in range(1, pages + 1):  # 1-based
            out = os.path.join(out_dir, f"{name}-{i}.svg")
            _run(drawio, [*SVG_OPTS, "--page-index", str(i), "-o", out, src])
            _stabilise_flow_ids(out)
            _append_newline(out)
            produced.append(out)

    if args.png:
        png_dir = os.path.abspath(args.png_dir) if args.png_dir else out_dir
        os.makedirs(png_dir, exist_ok=True)
        png = os.path.join(png_dir, f"{name}.png")
        _run(drawio, ["-x", "-f", "png", "--width", str(args.png_width), "-b", "10", "-o", png, src])
        if not args.no_quantize:
            tool = quantize_png(png)
            print(f"png: 256-colour palette via {tool}" if tool else
                  "png: kept 24-bit -- install Pillow or ImageMagick to quantize")
        produced.append(png)

    print(f"\nexported {len(produced)} file(s):")
    over = []
    budgets = {".svg": args.budget_kb * 1024, ".png": args.png_budget_kb * 1024}
    for f in produced:
        size = os.path.getsize(f)
        budget = budgets.get(os.path.splitext(f)[1])
        flag = ""
        if budget is not None and size > budget:
            flag = f"  OVER BUDGET ({budget // 1024} KB)"
            over.append(f)
        print(f"  {size / 1024:8.1f} KB  {os.path.relpath(f)}{flag}")

    if over:
        print(
            f"\n{len(over)} file(s) over budget -- reduce embedded raster logos or their "
            f"resolution, or lower --png-width.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
