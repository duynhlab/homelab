#!/usr/bin/env python3
"""sequence.py -- the sequence view of a Diagram IR (`diagram.question: sequence`).

generate.py hands an IR here when it asks for one scenario told as ordered
messages. The IR carries order only, never a coordinate:

  * `nodes` are the participants, left to right in IR order;
  * `boundaries` are tier frames around adjacent participants and their
    lifelines (Edge / Services / Data), nested like every other frame;
  * `edges` are the messages, top to bottom in IR order. `type` gives the
    colour (the eight relationship kinds), `kind` the arrow: call, return,
    async or self;
  * `phases` are horizontal bands, each over a run of consecutive messages.

Everything else is derived: column spacing from the labels between two
lifelines, step numbers from the order, activation bars from each call and the
return that names it, band heights from the messages a phase holds. Two phases
never overlap. No Graphviz is involved; the output is deterministic.
"""
from __future__ import annotations

import html
import math
import xml.etree.ElementTree as ET

from _common import load_preset, role_style, text_width

GRID = 10
ROW = 44               # px between two messages
HEAD_GAP = 50          # px from the participant boxes to the first message
PHASE_GAP = 18         # extra px where one phase ends and the next begins
NOTE_H = 16            # extra px under a message that carries a note
SELF_W = 34            # px a self-message loop reaches right of its lifeline
SELF_H = 22            # px between the two runs of a self-message loop
ACT_W = 8              # px width of an activation bar
ACT_STEP = 4           # px a nested activation bar shifts right
BADGE = 14             # px diameter of a step badge
TIER_PAD = 18          # px between a frame border and what it holds, per nesting level
TIER_TITLE = 32        # px of frame height above its content, per nesting level
TIER_FOOT = 12         # px of frame height below the lifelines, per nesting level
COL_GAP = 40           # px between two participant boxes with no frame border between them
LABEL_ABOVE = 18       # px a message label needs above its line
BAND_PAD = 8           # px a band reaches past the first / last message it holds
BAND_GAP = 3           # px each band stays clear of the boundary it shares with its neighbour
BAND_SIDE = 14         # px a band reaches right of the widest frame
BAND_GUTTER_MIN = 110  # px of label column left of the participants when the IR has phases
BAND_FILLS = ("#F1F5F9", "#F8FAFC")   # alternating neutral fills; never a role colour
BAND_STROKE = "none"    # a band is a wash of colour; the gap to its neighbour is its edge
FRAME_STROKE = "#CBD5E1"
HAIRLINE = 1           # px stroke of frames and participant boxes: a sequence is mostly lines, so they stay fine
LIFELINE = "#94A3B8"
BORDER_CLEAR = 4       # px a message keeps from every band and frame border (validate.py)
MAX_PARTICIPANTS = 8   # more than this and the view should be split (validate.py)
MAX_STEPS = 20

KIND_ARROW = {
    "call": "endArrow=classic;endFill=1;",
    "return": "endArrow=open;dashed=1;",
    "async": "endArrow=open;",
    "self": "endArrow=classic;endFill=1;",
}
LEGEND_KIND = {"return": "return (dashed)", "async": "async, no reply", "self": "own step"}


def kind(e: dict) -> str:
    return e.get("kind", "call")


def label_width(e: dict) -> float:
    """Px the message's text needs between two lifelines: its label, or its note if longer."""
    import generate
    w = max(text_width(line, generate.EDGE_FONT) for line in generate._edge_label(e).split("\n"))
    if e.get("note"):
        w = max(w, text_width(e["note"], generate.EDGE_FONT - 1))
    return w + 6


def _chain(ir: dict, nid_parent: str | None) -> list[str]:
    """Frames around a participant, outermost first."""
    bounds = {b["id"]: b for b in ir.get("boundaries", [])}
    out, cur = [], nid_parent
    while cur and cur in bounds and cur not in out:
        out.append(cur)
        cur = bounds[cur].get("parent")
    return out[::-1]


# ------------------------------------------------------------------------ checks

def problems(ir: dict) -> list[tuple[str, list[str], str]]:
    """Sequence-only referential checks; generate.ir_problems runs the shared ones first."""
    out: list[tuple[str, list[str], str]] = []
    nodes = [n["id"] for n in ir["nodes"]]
    order = {e["id"]: i for i, e in enumerate(ir["edges"])}
    edges = {e["id"]: e for e in ir["edges"]}

    for e in ir["edges"]:
        same = e["source"] == e["target"]
        if same != (kind(e) == "self"):
            out.append(("structural.self_message", [e["id"]],
                        f"message '{e['id']}': `kind: self` and source = target go together"))
        if e["target"] not in nodes:
            continue  # a message into a frame: already reported as connectivity.dangling_edge
        if kind(e) != "return":
            if e.get("reply_to"):
                out.append(("structural.reply_unknown", [e["id"]],
                            f"message '{e['id']}' has `reply_to` but is not `kind: return`"))
            continue
        call = edges.get(e.get("reply_to") or "")
        if call is None or order[call["id"]] >= order[e["id"]] or kind(call) != "call":
            out.append(("structural.reply_unknown", [e["id"]],
                        f"return '{e['id']}' must name an earlier `call` in `reply_to`"))
        elif (e["source"], e["target"]) != (call["target"], call["source"]):
            out.append(("structural.reply_direction", [e["id"], call["id"]],
                        f"return '{e['id']}' must run from '{call['target']}' back to '{call['source']}'"))
    answered: dict[str, str] = {}
    for e in ir["edges"]:
        if kind(e) == "return" and e.get("reply_to") in edges:
            if e["reply_to"] in answered:
                out.append(("structural.reply_unknown", [e["id"], answered[e["reply_to"]]],
                            f"call '{e['reply_to']}' is answered by both '{answered[e['reply_to']]}' and '{e['id']}'"))
            answered[e["reply_to"]] = e["id"]

    last = -1
    for p in ir.get("phases", []):
        if p["from"] not in order or p["to"] not in order:
            out.append(("structural.phase_unknown_message", [p["id"]],
                        f"phase '{p['id']}' names a message that does not exist"))
            continue
        a, b = order[p["from"]], order[p["to"]]
        if a > b:
            out.append(("structural.phase_order", [p["id"]], f"phase '{p['id']}' ends before it starts"))
        elif b <= last:
            out.append(("structural.phase_order", [p["id"]],
                        f"phase '{p['id']}' is listed after a phase that follows it; list phases in message order"))
        elif a <= last:
            out.append(("structural.phase_overlap", [p["id"]],
                        f"phase '{p['id']}' starts inside the phase before it; two phases never share a message"))
        last = max(last, b)

    # A frame is one rectangle: its participants must sit side by side.
    chains = [_chain(ir, n.get("parent")) for n in ir["nodes"]]
    for b in ir.get("boundaries", []):
        cols = [i for i, c in enumerate(chains) if b["id"] in c]
        if cols and cols != list(range(cols[0], cols[-1] + 1)):
            out.append(("structural.frame_not_adjacent", [b["id"]],
                        f"frame '{b['id']}' holds participants that are not next to each other; reorder `nodes`"))
    return out


# ------------------------------------------------------------------------ layout

def _ceil(v: float, g: int = GRID) -> int:
    return int(math.ceil(v / g) * g)


class SeqLayout:
    """Absolute geometry of a sequence view, all derived from IR order.

    head[node]   [x, y, w, h] of the participant box
    cx[node]     x of its lifeline
    msg[edge]    {step, y, x0, x1, loop}; `loop` > 0 for a self-message
    act          [{call, node, x, y0, y1, w}] activation bars
    frame[b]     [x, y, w, h] tier frames
    phase[p]     [x, y, w, h] phase bands;  phase_label[p] their label cells
    """

    def __init__(self, ir: dict, P: dict):
        import generate
        self.ir = ir
        nodes = ir["nodes"]
        ids = [n["id"] for n in nodes]
        col = {nid: i for i, nid in enumerate(ids)}
        sizes = {n["id"]: generate.node_size(n, P["font"]["fontSize"]) for n in nodes}
        head_h = max(h for _, h in sizes.values())
        chains = {n["id"]: _chain(ir, n.get("parent")) for n in nodes}
        bounds = {b["id"]: b for b in ir.get("boundaries", [])}
        members = {b: [nid for nid in ids if b in chains[nid]] for b in bounds}
        members = {b: m for b, m in members.items() if m}

        def height(fid: str) -> int:  # nesting levels of frames below this one
            kids = [b for b in members if bounds[b].get("parent") == fid]
            return 1 + max((height(k) for k in kids), default=0)

        self._level = {b: height(b) for b in members}
        edges = ir["edges"]
        steps = {e["id"]: i + 1 for i, e in enumerate(edges)}
        selfs = [e for e in edges if kind(e) == "self"]

        # --- columns: half-widths, then the gap each pair of neighbours needs
        left = {nid: sizes[nid][0] / 2 for nid in ids}
        right = dict(left)
        for e in selfs:
            right[e["source"]] = max(right[e["source"]], ACT_W + SELF_W + 8 + label_width(e))
        gaps = []
        for a, b in zip(ids, ids[1:]):
            ca, cb = chains[a], chains[b]
            k = next((i for i, (x, y) in enumerate(zip(ca, cb)) if x != y), min(len(ca), len(cb)))
            closing = TIER_PAD * self._level[ca[k]] if len(ca) > k else 0
            opening = TIER_PAD * self._level[cb[k]] if len(cb) > k else 0
            gaps.append(max(COL_GAP, closing + opening + 14) if closing or opening else COL_GAP)
        centre_gap = [right[a] + g + left[b] for (a, b), g in zip(zip(ids, ids[1:]), gaps)]
        # A label must fit between the two lifelines its message joins: widen
        # the columns it spans, shortest messages first.
        for e in sorted((e for e in edges if kind(e) != "self"),
                        key=lambda e: (abs(col[e["source"]] - col[e["target"]]), steps[e["id"]])):
            lo, hi = sorted((col[e["source"]], col[e["target"]]))
            need = label_width(e) + 2 * BADGE + 34
            have = sum(centre_gap[lo:hi])
            if have < need:
                for i in range(lo, hi):
                    centre_gap[i] += (need - have) / (hi - lo)
        centre_gap = [_ceil(g) for g in centre_gap]

        phases = [p for p in ir.get("phases", [])]
        gutter = 0
        if phases:
            gutter = max(BAND_GUTTER_MIN, _ceil(max(text_width(p["label"], 11, bold=True) for p in phases) + 34))
        outer = max((TIER_PAD * self._level[c[0]] for c in [chains[ids[0]]] if c), default=0)
        x = generate.MARGIN_X + gutter + outer + left[ids[0]]
        self.cx: dict[str, float] = {}
        for i, nid in enumerate(ids):
            self.cx[nid] = _ceil(x, 5)
            if i < len(centre_gap):
                x = self.cx[nid] + centre_gap[i]

        depth = max((len(c) for c in chains.values()), default=0)
        head_y = generate.TOP + TIER_TITLE * depth
        self.head = {nid: [self.cx[nid] - sizes[nid][0] / 2, head_y, sizes[nid][0], head_h] for nid in ids}

        # --- messages, top to bottom
        phase_of: dict[str, str] = {}
        order = [e["id"] for e in edges]
        for p in phases:
            for eid in order[order.index(p["from"]): order.index(p["to"]) + 1]:
                phase_of[eid] = p["id"]
        self.msg: dict[str, dict] = {}
        y, prev = head_y + head_h + HEAD_GAP, None
        for e in edges:
            if prev is not None and phase_of.get(e["id"]) != phase_of.get(prev):
                y += PHASE_GAP
            loop = SELF_H if kind(e) == "self" else 0
            self.msg[e["id"]] = {"step": steps[e["id"]], "y": y, "loop": loop, "note": bool(e.get("note"))}
            y += ROW + loop + (NOTE_H if e.get("note") else 0)
            prev = e["id"]
        self.life_bottom = y - ROW + 30

        # --- activation bars: a call opens one on its target, its return closes it
        reply = {e["reply_to"]: e["id"] for e in edges if kind(e) == "return"}
        self.act: list[dict] = []
        for e in edges:
            if kind(e) != "call" or e["id"] not in reply:
                continue
            y0, y1 = self.msg[e["id"]]["y"], self.msg[reply[e["id"]]]["y"]
            level = sum(1 for a in self.act if a["node"] == e["target"] and a["y0"] <= y0 <= a["y1"])
            self.act.append({"call": e["id"], "node": e["target"], "y0": y0, "y1": y1, "w": ACT_W,
                             "x": self.cx[e["target"]] - ACT_W / 2 + ACT_STEP * level})

        def port(nid: str, y: float, toward: int) -> float:
            """x where a message meets `nid` at `y`: the side of its bar facing the other end."""
            bars = [a for a in self.act if a["node"] == nid and a["y0"] <= y <= a["y1"]]
            if not bars:
                return self.cx[nid]
            return max(a["x"] + a["w"] for a in bars) if toward > 0 else min(a["x"] for a in bars)

        for e in edges:
            m = self.msg[e["id"]]
            if kind(e) == "self":
                m["x0"] = m["x1"] = port(e["source"], m["y"], +1)
                continue
            d = 1 if col[e["target"]] > col[e["source"]] else -1
            m["x0"], m["x1"] = port(e["source"], m["y"], d), port(e["target"], m["y"], -d)
            # A message that passes other lifelines keeps its label in the first
            # gap, beside its source, where no lifeline runs through the text.
            m["label_x"] = (m["x0"] + m["x1"]) / 2
            m["crossed"] = False
            if abs(col[e["target"]] - col[e["source"]]) > 1:
                first = self.cx[ids[col[e["source"]] + d]]
                room = abs(first - m["x0"]) - BADGE - 20
                if label_width(e) <= room:
                    m["label_x"] = m["x0"] + d * (BADGE + 14 + room / 2)
                else:
                    m["crossed"] = True

        # --- tier frames: headers, lifelines and one pad per nesting level
        self.frame: dict[str, list[float]] = {}
        for b, mem in members.items():
            lv = self._level[b]
            x0 = min(self.cx[n] - left[n] for n in mem) - TIER_PAD * lv
            x1 = max(self.cx[n] + right[n] for n in mem) + TIER_PAD * lv
            y0 = head_y - TIER_TITLE * lv
            self.frame[b] = [x0, y0, x1 - x0, self.life_bottom + TIER_FOOT * lv - y0]

        # --- phase bands: full width, stacked, never overlapping
        self.right = max([self.cx[n] + right[n] for n in ids] + [f[0] + f[2] for f in self.frame.values()])
        self.bottom = max([self.life_bottom] + [f[1] + f[3] for f in self.frame.values()])
        self.gutter = gutter
        self.phase: dict[str, list[float]] = {}
        self.phase_label: dict[str, list[float]] = {}
        spans = []
        for p in phases:
            first, end = self.msg[p["from"]], self.msg[p["to"]]
            spans.append([p, first["y"] - LABEL_ABOVE,
                          end["y"] + end["loop"] + (NOTE_H if end["note"] else 0) + 10,
                          order.index(p["from"]), order.index(p["to"])])
        for k, (p, top, bot, a, b) in enumerate(spans):
            y0 = top - BAND_PAD
            y1 = bot + BAND_PAD
            if k and spans[k - 1][4] + 1 == a:      # the phase above ends on the message before this one
                y0 = (spans[k - 1][2] + top) / 2 + BAND_GAP
            if k + 1 < len(spans) and spans[k + 1][3] == b + 1:
                y1 = (bot + spans[k + 1][1]) / 2 - BAND_GAP
            y0, y1 = round(y0), round(y1)
            w = self.right + BAND_SIDE - generate.MARGIN_X
            self.phase[p["id"]] = [generate.MARGIN_X, y0, w, y1 - y0]
            self.phase_label[p["id"]] = [generate.MARGIN_X + 10, y0 + 6, gutter - 24, y1 - y0 - 12]
        if phases:
            self.right += BAND_SIDE


def layout(ir: dict, P: dict | None = None) -> SeqLayout:
    return SeqLayout(ir, P or load_preset())


# -------------------------------------------------------------------------- emit

def message_style(e: dict, P: dict, ir: dict, step: int = 0) -> str:
    """Colour and weight from the relationship `type`; arrow and dash from `kind`.

    A message never takes `flowAnimation`: moving dashes would make a call look
    like a return. A message whose type is in `diagram.animate` carries
    `step=<n>` instead, which export.py turns into its turn in the SVG."""
    import generate
    st = generate.edge_style(e, P)
    if step and generate.animated(e, ir):
        st += f"step={step};"
    drop = ("edgeStyle=", "endArrow=", "endFill=", "startArrow=", "startFill=", "labelBackgroundColor=")
    st = ";".join(p for p in st.split(";") if p and not p.startswith(drop)) + ";"
    st += KIND_ARROW[kind(e)]
    if kind(e) == "self":
        st += "edgeStyle=orthogonalEdgeStyle;"
    side = "align=left;" if kind(e) == "self" else "align=center;"
    return st + side + "verticalAlign=bottom;labelBackgroundColor=none;"


def build(ir: dict) -> str:
    import generate
    from generate import _cell, _num

    P = load_preset()
    font, FR = P["font"], P["frame"]
    lay = layout(ir, P)
    X0 = generate.MARGIN_X

    mxfile = ET.Element("mxfile", {"host": "homelab-drawio"})
    diag = ET.SubElement(mxfile, "diagram", {"id": ir["diagram"]["id"], "name": ir["diagram"]["title"]})
    model = ET.SubElement(diag, "mxGraphModel", {
        "dx": "1600", "dy": "1000", "grid": "1", "gridSize": str(GRID), "guides": "1", "tooltips": "1",
        "connect": "1", "arrows": "1", "fold": "1", "page": "0", "pageScale": "1", "math": "0", "shadow": "0"})
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", {"id": "0"})
    ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})

    text = f"text;html=1;whiteSpace=wrap;align=left;verticalAlign=top;fontFamily={font['fontFamily']};"
    title_w = max(lay.right - X0, _ceil(text_width(ir["diagram"]["title"], 18, bold=True) + 20))
    _cell(root, "title", html.escape(ir["diagram"]["title"], quote=False),
          text + "fontSize=18;fontColor=#1E293B;fontStyle=1;", "1", (X0, 24, title_w, 28))
    _cell(root, "scope", html.escape(ir["diagram"]["scope"], quote=False),
          text + "fontSize=12;fontColor=#475569;", "1", (X0, 54, title_w, 36))

    # 1. phase bands, behind everything
    for k, p in enumerate(ir.get("phases", [])):
        _cell(root, "phase-" + p["id"], "",
              f"rounded=1;arcSize=6;absoluteArcSize=1;band=1;html=1;fillColor={BAND_FILLS[k % 2]};"
              f"strokeColor={BAND_STROKE};strokeWidth=1;", "1", tuple(lay.phase[p["id"]]))
        _cell(root, "phase-" + p["id"] + "-label", f"<b>{html.escape(p['label'], quote=False)}</b>",
              text + "fontSize=11;fontColor=#475569;", "1", tuple(lay.phase_label[p["id"]]))

    # 2. tier frames (no fill: the bands show through) with the participant boxes inside
    def origin(parent: str | None) -> tuple[float, float]:
        return (lay.frame[parent][0], lay.frame[parent][1]) if parent else (0, 0)

    def titled(fid: str) -> str:
        t = generate.frame_title_style(ir, fid)
        side = "align=right;spacingRight=10;" if t["align"] == "right" else "align=left;spacingLeft=10;"
        return (P["shapes"]["container"].replace("arcSize=12", "arcSize=8") +
                f"fillColor=none;strokeColor={FRAME_STROKE};strokeWidth={HAIRLINE};fontColor={t['fontColor']};fontFamily={font['fontFamily']};"
                f"fontSize={t['fontSize']};fontStyle={FR['fontStyle']};{side}spacingTop=2;")

    def emit_frames(parent: str | None) -> None:
        for b in ir.get("boundaries", []):
            if b.get("parent") == parent and b["id"] in lay.frame:
                x, y, w, h = lay.frame[b["id"]]
                ox, oy = origin(parent)
                _cell(root, b["id"], html.escape(b["label"], quote=False), titled(b["id"]),
                      parent or "1", (x - ox, y - oy, w, h))
                emit_frames(b["id"])
                for n in ir["nodes"]:
                    if n.get("parent") == b["id"]:
                        emit_head(n)

    def emit_head(n: dict) -> None:
        x, y, w, h = lay.head[n["id"]]
        ox, oy = origin(n.get("parent"))
        style = generate._replace_attr(generate.node_style(n, P), "strokeWidth", str(HAIRLINE))
        _cell(root, n["id"], generate.label_html(n["label"]), style, n.get("parent") or "1", (x - ox, y - oy, w, h))

    emit_frames(None)
    for n in ir["nodes"]:
        if not n.get("parent"):
            emit_head(n)

    # 3. lifelines, 4. activation bars
    for n in ir["nodes"]:
        x, y, w, h = lay.head[n["id"]]
        _cell(root, "lifeline-" + n["id"], "",
              f"line;direction=south;html=1;dashed=1;dashPattern=2 4;strokeColor={LIFELINE};strokeWidth=0.75;",
              "1", (lay.cx[n["id"]] - 5, y + h, 10, lay.life_bottom - (y + h)))
    role = {n["id"]: n["role"] for n in ir["nodes"]}
    for a in lay.act:
        rs = role_style(role[a["node"]])
        _cell(root, "act-" + a["call"], "",
              f"rounded=1;absoluteArcSize=1;arcSize=4;html=1;fillColor={rs['fillColor']};"
              f"strokeColor={rs['strokeColor']};strokeWidth=0.75;", "1", (a["x"], a["y0"], a["w"], a["y1"] - a["y0"]))

    # 5. messages, then their step badges and notes
    for e in ir["edges"]:
        m = lay.msg[e["id"]]
        c = _cell(root, e["id"], html.escape(generate._edge_label(e), quote=False),
                  message_style(e, P, ir, m["step"]), "1", None, vertex=False)
        g = ET.SubElement(c, "mxGeometry", {"relative": "1", "as": "geometry"})
        if not m["loop"] and m["label_x"] != (m["x0"] + m["x1"]) / 2:
            g.set("x", _num(round(2 * (m["label_x"] - m["x0"]) / (m["x1"] - m["x0"]) - 1, 3)))
        ET.SubElement(g, "mxPoint", {"x": _num(m["x0"]), "y": _num(m["y"]), "as": "sourcePoint"})
        ET.SubElement(g, "mxPoint", {"x": _num(m["x1"]), "y": _num(m["y"] + m["loop"]), "as": "targetPoint"})
        if m["loop"]:
            arr = ET.SubElement(g, "Array", {"as": "points"})
            for px, py in ((m["x0"] + SELF_W, m["y"]), (m["x0"] + SELF_W, m["y"] + m["loop"])):
                ET.SubElement(arr, "mxPoint", {"x": _num(px), "y": _num(py)})
            g.set("x", "0")
            ET.SubElement(g, "mxPoint", {"x": "8", "y": _num(m["loop"] / 2 + 6), "as": "offset"})
    for e in ir["edges"]:
        m = lay.msg[e["id"]]
        stroke = _stroke(message_style(e, P, ir))
        d = 1 if m["x1"] >= m["x0"] else -1
        bx = m["x0"] + (SELF_W / 2 if m["loop"] else d * (BADGE / 2 + 8))
        _cell(root, "step-" + e["id"], str(m["step"]),
              f"ellipse;html=1;aspect=fixed;fillColor=#FFFFFF;strokeColor={stroke};strokeWidth=1;"
              f"fontFamily={font['fontFamily']};fontSize=8;fontStyle=1;fontColor=#1E293B;",
              "1", (bx - BADGE / 2, m["y"] - BADGE / 2, BADGE, BADGE))
        if e.get("note"):
            lo, hi = sorted((m["x0"], m["x1"]))
            if m["loop"]:
                lo, hi = m["x0"] + SELF_W + 8, m["x0"] + SELF_W + 8 + label_width(e)
            _cell(root, "msgnote-" + e["id"], html.escape(e["note"], quote=False),
                  f"text;html=1;whiteSpace=nowrap;align={'left' if m['loop'] else 'center'};verticalAlign=top;"
                  f"fontFamily={font['fontFamily']};fontSize={generate.EDGE_FONT - 1};fontStyle=2;fontColor=#64748B;",
                  "1", (lo, m["y"] + m["loop"] + 3, hi - lo, NOTE_H - 2))

    # 6. notes and the legend, under the drawing
    frame_style = (P["shapes"]["container"] + f"fillColor={FR['fillColor']};strokeColor={FR['strokeColor']};"
                   f"strokeWidth={HAIRLINE};fontColor={FR['fontColor']};fontFamily={font['fontFamily']};"
                   f"fontSize={FR['fontSize']};fontStyle={FR['fontStyle']};align=left;spacingLeft=10;spacingTop=2;")
    width = max(lay.right - X0, 640)
    y = lay.bottom + 30
    for note in ir.get("notes", []):
        y = generate._note(root, note, font, X0, y, width) + 12
    kinds = []
    for e in ir["edges"]:
        if kind(e) in LEGEND_KIND and kind(e) not in kinds:
            kinds.append(kind(e))
    extra = [(k, LEGEND_KIND[k], P["edges"]["dependency"].replace("endArrow=open;", "") + KIND_ARROW[k])
             for k in kinds]
    still = dict(ir, diagram={k: v for k, v in ir["diagram"].items() if k != "animate"})  # samples do not move
    generate._legend(root, still, P, X0, y + 18, width, frame_style, extra_edges=extra)
    ET.indent(mxfile, "  ")
    return ET.tostring(mxfile, encoding="unicode") + "\n"


def _stroke(style: str) -> str:
    return next((p.split("=", 1)[1] for p in style.split(";") if p.startswith("strokeColor=")), "#475569")
