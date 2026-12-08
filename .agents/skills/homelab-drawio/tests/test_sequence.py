#!/usr/bin/env python3
"""Tests for the sequence view (sequence.py; `diagram.question: sequence`).

Run: python3 -m unittest discover -s tests  (from the skill directory)
Needs PyYAML and jsonschema; no Graphviz, no network, no drawio binary.
"""
from __future__ import annotations

import copy
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SKILL, "scripts"))

try:
    import jsonschema  # noqa: F401
    import yaml
    import export
    import generate
    import sequence
    import validate
    HAVE_DEPS = True
except ImportError:
    HAVE_DEPS = False

BASE = {
    "diagram": {"id": "seq", "title": "Test — cache miss", "scope": "unit test", "question": "sequence",
                "level": "L3", "animate": ["traffic"]},
    "boundaries": [
        {"id": "cluster", "label": "Kind cluster · homelab"},
        {"id": "f_edge", "label": "Edge", "parent": "cluster"},
        {"id": "f_apps", "label": "Services", "parent": "cluster"},
        {"id": "f_data", "label": "Data", "parent": "cluster"},
    ],
    "nodes": [
        {"id": "client", "label": "Browser", "role": "external"},
        {"id": "gw", "label": "Envoy Gateway", "role": "edge", "icon": "envoy", "parent": "f_edge"},
        {"id": "api", "label": "product-service", "role": "service", "parent": "f_apps"},
        {"id": "cache", "label": "Valkey", "role": "data", "icon": "valkey", "parent": "f_data"},
        {"id": "db", "label": "product-db", "role": "data", "parent": "f_data"},
    ],
    "edges": [
        {"id": "m1", "source": "client", "target": "gw", "type": "traffic", "label": "GET /products/42"},
        {"id": "m2", "source": "gw", "target": "api", "type": "traffic", "label": "route"},
        {"id": "m3", "source": "api", "target": "cache", "type": "data", "label": "GET product:42"},
        {"id": "m4", "source": "cache", "target": "api", "type": "data", "label": "miss",
         "kind": "return", "reply_to": "m3"},
        {"id": "m5", "source": "api", "target": "db", "type": "data", "label": "SELECT", "note": "through the pooler"},
        {"id": "m6", "source": "db", "target": "api", "type": "data", "label": "row",
         "kind": "return", "reply_to": "m5"},
        {"id": "m7", "source": "api", "target": "cache", "type": "data", "label": "SET product:42", "kind": "async"},
        {"id": "m8", "source": "api", "target": "gw", "type": "traffic", "label": "200",
         "kind": "return", "reply_to": "m2"},
        {"id": "m9", "source": "gw", "target": "client", "type": "traffic", "label": "200",
         "kind": "return", "reply_to": "m1"},
    ],
    "phases": [
        {"id": "p_req", "label": "Request", "from": "m1", "to": "m2"},
        {"id": "p_miss", "label": "Cache miss", "from": "m3", "to": "m4"},
        {"id": "p_read", "label": "Read through", "from": "m5", "to": "m7"},
        {"id": "p_reply", "label": "Reply", "from": "m8", "to": "m9"},
    ],
}


def _ir(**changes) -> dict:
    ir = copy.deepcopy(BASE)
    for k, v in changes.items():
        if v is None:
            ir.pop(k, None)
        else:
            ir[k] = v
    return ir


def _edge(ir: dict, eid: str) -> dict:
    return next(e for e in ir["edges"] if e["id"] == eid)


def _cells(xml: str) -> dict[str, ET.Element]:
    return {c.get("id"): c for c in ET.fromstring(xml).iter("mxCell")}


def _rules(problems) -> set[str]:
    return {p[0] for p in problems}


@unittest.skipUnless(HAVE_DEPS, "needs PyYAML and jsonschema")
class TestSequenceLayout(unittest.TestCase):
    def setUp(self):
        self.ir = _ir()
        self.lay = sequence.layout(self.ir)

    def test_base_ir_is_valid(self):
        self.assertEqual(generate.ir_problems(self.ir), [])

    def test_participants_left_to_right_on_one_row(self):
        xs = [self.lay.head[n["id"]][0] for n in self.ir["nodes"]]
        self.assertEqual(xs, sorted(xs))
        self.assertEqual(len({self.lay.head[n["id"]][1] for n in self.ir["nodes"]}), 1)
        for a, b in zip(self.ir["nodes"], self.ir["nodes"][1:]):
            ha, hb = self.lay.head[a["id"]], self.lay.head[b["id"]]
            self.assertGreater(hb[0], ha[0] + ha[2])  # headers never touch

    def test_messages_run_top_to_bottom_and_are_numbered(self):
        ys = [self.lay.msg[e["id"]]["y"] for e in self.ir["edges"]]
        self.assertEqual(ys, sorted(set(ys)))
        self.assertEqual([self.lay.msg[e["id"]]["step"] for e in self.ir["edges"]], list(range(1, 10)))
        head_bottom = max(h[1] + h[3] for h in self.lay.head.values())
        self.assertGreater(ys[0], head_bottom)

    def test_message_ends_sit_on_its_participants(self):
        for e in self.ir["edges"]:
            m = self.lay.msg[e["id"]]
            for nid, x in ((e["source"], m["x0"]), (e["target"], m["x1"])):
                self.assertLessEqual(abs(x - self.lay.cx[nid]), 12, e["id"])

    def test_columns_fit_the_labels_between_them(self):
        for e in self.ir["edges"]:
            m = self.lay.msg[e["id"]]
            self.assertGreaterEqual(abs(m["x1"] - m["x0"]), sequence.label_width(e) + 20, e["id"])

    def test_a_call_opens_a_bar_its_reply_closes(self):
        acts = {a["call"]: a for a in self.lay.act}
        self.assertEqual(set(acts), {"m1", "m2", "m3", "m5"})  # async m7 opens none
        for call, reply, on in (("m3", "m4", "cache"), ("m5", "m6", "db"), ("m2", "m8", "api"), ("m1", "m9", "gw")):
            a = acts[call]
            self.assertEqual(a["node"], on)
            self.assertEqual((a["y0"], a["y1"]), (self.lay.msg[call]["y"], self.lay.msg[reply]["y"]))
            self.assertLessEqual(abs(a["x"] + a["w"] / 2 - self.lay.cx[on]), 6)

    def test_phases_stack_without_overlap_and_hold_their_messages(self):
        rects = [self.lay.phase[p["id"]] for p in self.ir["phases"]]
        for upper, lower in zip(rects, rects[1:]):
            self.assertLess(upper[1] + upper[3], lower[1])  # a visible gap, never stacked
        for p in self.ir["phases"]:
            x, y, w, h = self.lay.phase[p["id"]]
            ids = [e["id"] for e in self.ir["edges"]]
            for eid in ids[ids.index(p["from"]): ids.index(p["to"]) + 1]:
                my = self.lay.msg[eid]["y"]
                self.assertGreaterEqual(my - y, sequence.BORDER_CLEAR, eid)
                self.assertGreaterEqual(y + h - my, sequence.BORDER_CLEAR, eid)
        widths = {(r[0], r[2]) for r in rects}
        self.assertEqual(len(widths), 1)  # every band spans the same full width

    def test_phase_labels_get_their_own_column(self):
        left = min(f[0] for f in self.lay.frame.values())
        left = min(left, min(h[0] for h in self.lay.head.values()))
        for p in self.ir["phases"]:
            lx, ly, lw, lh = self.lay.phase_label[p["id"]]
            self.assertLessEqual(lx + lw, left)

    def test_tier_frames_wrap_headers_and_lifelines(self):
        f = self.lay.frame
        for n in self.ir["nodes"]:
            if not n.get("parent"):
                continue
            x, y, w, h = f[n["parent"]]
            hx, hy, hw, hh = self.lay.head[n["id"]]
            self.assertTrue(x < hx and hx + hw < x + w and y < hy, n["id"])
            self.assertGreater(y + h, self.lay.life_bottom)
        cx, cy, cw, ch = f["cluster"]
        for inner in ("f_edge", "f_apps", "f_data"):
            x, y, w, h = f[inner]
            self.assertTrue(cx < x and x + w < cx + cw and cy < y and y + h < cy + ch, inner)
        for a, b in (("f_edge", "f_apps"), ("f_apps", "f_data")):
            self.assertLess(f[a][0] + f[a][2], f[b][0])
        self.assertLess(self.lay.head["client"][0] + self.lay.head["client"][2], cx)  # external stays outside

    def test_no_pixels_in_the_ir(self):
        import json
        with open(os.path.join(SKILL, "schema", "diagram-ir.schema.json"), encoding="utf-8") as fh:
            props = json.load(fh)["properties"]["phases"]["items"]["properties"]
        self.assertEqual(set(props), {"id", "label", "from", "to"})

    def test_self_message_takes_a_loop(self):
        ir = _ir()
        ir["edges"].insert(4, {"id": "ms", "source": "api", "target": "api", "type": "control",
                               "label": "take lock", "kind": "self"})
        ir["phases"][2]["from"] = "ms"
        lay = sequence.layout(ir)
        m = lay.msg["ms"]
        self.assertGreater(m["loop"], 0)
        self.assertGreater(lay.msg["m5"]["y"], m["y"] + m["loop"])


@unittest.skipUnless(HAVE_DEPS, "needs PyYAML and jsonschema")
class TestSequenceBuild(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(generate.build(_ir()), generate.build(_ir()))

    def test_needs_no_layers_and_no_graphviz(self):
        self.assertNotIn("layers", BASE)
        real, generate.run_dot = generate.run_dot, lambda src: (_ for _ in ()).throw(AssertionError("dot called"))
        try:
            generate.build(_ir())
        finally:
            generate.run_dot = real

    def test_cells_and_z_order(self):
        xml = generate.build(_ir())
        order = [c.get("id") for c in ET.fromstring(xml).iter("mxCell")]

        def first(prefix):
            return next(i for i, cid in enumerate(order) if cid and cid.startswith(prefix))

        self.assertLess(first("phase-"), order.index("cluster"))        # bands sit behind everything
        self.assertLess(order.index("cluster"), first("lifeline-"))
        self.assertLess(first("lifeline-"), first("act-"))
        self.assertLess(first("act-"), order.index("m1"))
        self.assertLess(order.index("m9"), order.index("legend"))
        cells = _cells(xml)
        for nid in ("client", "gw", "api", "cache", "db"):
            self.assertIn("lifeline-" + nid, cells)
        self.assertEqual(cells["gw"].get("parent"), "f_edge")
        self.assertIn("image=data:image/png,", cells["gw"].get("style"))

    def test_step_badges_count_up(self):
        cells = _cells(generate.build(_ir()))
        self.assertEqual([cells[f"step-m{i}"].get("value") for i in range(1, 10)], [str(i) for i in range(1, 10)])

    def test_arrow_follows_kind_and_colour_follows_type(self):
        cells = _cells(generate.build(_ir()))
        call, ret, asy = (cells[i].get("style") for i in ("m3", "m4", "m7"))
        self.assertIn("endArrow=classic", call)
        self.assertNotIn("dashed=1", call)
        self.assertIn("dashed=1", ret)
        self.assertIn("endArrow=open", ret)
        self.assertIn("endArrow=open", asy)
        self.assertNotIn("dashed=1", asy)
        for st in (call, ret, asy):
            self.assertIn("strokeColor=#16A34A", st)     # the `data` colour
            self.assertNotIn("orthogonalEdgeStyle", st)  # a message is one straight run

    def test_animation_marks_only_the_chosen_types(self):
        cells = _cells(generate.build(_ir()))
        self.assertIn("step=1;", cells["m1"].get("style"))
        self.assertIn("step=9;", cells["m9"].get("style"))
        self.assertNotIn("step=", cells["m3"].get("style"))
        # Moving dashes would make a call read as a return, so nothing takes
        # flowAnimation -- not even the legend sample.
        self.assertFalse([cid for cid, c in cells.items() if "flowAnimation" in (c.get("style") or "")])

    def test_note_is_drawn_under_its_message(self):
        cells = _cells(generate.build(_ir()))
        self.assertEqual(cells["msgnote-m5"].get("value"), "through the pooler")

    def test_top_down_diagrams_still_need_layers(self):
        ir = _ir()
        ir["diagram"]["question"] = "request-path"
        self.assertIn("ir.schema", _rules(generate.ir_problems(ir)))


@unittest.skipUnless(HAVE_DEPS, "needs PyYAML and jsonschema")
class TestSequenceRejections(unittest.TestCase):
    def _problems(self, mutate) -> set[str]:
        ir = _ir()
        mutate(ir)
        return _rules(generate.ir_problems(ir))

    def test_phases_may_not_overlap(self):
        self.assertIn("structural.phase_overlap",
                      self._problems(lambda ir: ir["phases"][1].update({"from": "m2"})))

    def test_phases_follow_message_order(self):
        self.assertIn("structural.phase_order",
                      self._problems(lambda ir: ir["phases"][0].update({"from": "m2", "to": "m1"})))
        self.assertIn("structural.phase_order", self._problems(lambda ir: ir["phases"].reverse()))

    def test_phase_names_real_messages(self):
        self.assertIn("structural.phase_unknown_message",
                      self._problems(lambda ir: ir["phases"][0].update({"to": "nope"})))

    def test_reply_must_answer_an_earlier_call_backwards(self):
        self.assertIn("structural.reply_unknown",
                      self._problems(lambda ir: _edge(ir, "m4").update({"reply_to": "m5"})))  # m5 comes later
        self.assertIn("structural.reply_unknown",
                      self._problems(lambda ir: _edge(ir, "m4").update({"reply_to": "nope"})))
        self.assertIn("structural.reply_direction",
                      self._problems(lambda ir: _edge(ir, "m4").update({"target": "gw"})))
        self.assertIn("structural.reply_unknown",
                      self._problems(lambda ir: _edge(ir, "m6").update({"reply_to": "m3"})))  # answered twice

    def test_return_needs_reply_to(self):
        self.assertIn("structural.reply_unknown", self._problems(lambda ir: _edge(ir, "m4").pop("reply_to")))

    def test_self_message_is_declared(self):
        self.assertIn("structural.self_message",
                      self._problems(lambda ir: _edge(ir, "m7").update({"target": "api"})))
        self.assertIn("structural.self_message",
                      self._problems(lambda ir: _edge(ir, "m7").update({"kind": "self"})))

    def test_frame_members_are_adjacent(self):
        def split(ir):
            ir["nodes"][3]["parent"] = "f_apps"   # cache joins Services ...
            ir["nodes"][2]["parent"] = "f_data"   # ... and api joins Data: both frames are split
        self.assertIn("structural.frame_not_adjacent", self._problems(split))

    def test_message_cannot_target_a_frame(self):
        self.assertIn("connectivity.dangling_edge",
                      self._problems(lambda ir: _edge(ir, "m7").update({"target": "f_data"})))

    def test_sequence_only_fields_stay_out_of_top_down_irs(self):
        def mutate(ir):
            ir["diagram"]["question"] = "request-path"
            ir["layers"] = ["a"]
            for n in ir["nodes"]:
                n["layer"] = "a"
        self.assertIn("ir.schema", self._problems(mutate))  # phases / kind are sequence-only


@unittest.skipUnless(HAVE_DEPS, "needs PyYAML and jsonschema")
class TestSequenceGates(unittest.TestCase):
    def _validate(self, ir: dict) -> list[dict]:
        with tempfile.TemporaryDirectory() as tmp:
            irp, dp = os.path.join(tmp, "s.ir.yaml"), os.path.join(tmp, "s.drawio")
            with open(irp, "w", encoding="utf-8") as fh:
                yaml.safe_dump(ir, fh, sort_keys=False, allow_unicode=True)
            with open(dp, "w", encoding="utf-8") as fh:
                fh.write(generate.build(ir))
            return validate.validate(dp, irp)

    def test_fixture_passes_every_gate(self):
        found = self._validate(_ir())
        self.assertEqual([f for f in found if f["severity"] != "INFO"], [], found)

    def test_unanswered_call_warns(self):
        ir = _ir()
        ir["edges"] = [e for e in ir["edges"] if e["id"] != "m6"]
        found = self._validate(ir)
        self.assertEqual([(f["rule_id"], f["objects"]) for f in found if f["severity"] != "INFO"],
                         [("sequence.unanswered_call", ["m5"])])

    def test_long_views_warn(self):
        ir = _ir(phases=None)
        for i in range(sequence.MAX_STEPS):
            ir["edges"].append({"id": f"x{i}", "source": "api", "target": "cache", "type": "data",
                                "label": "ping", "kind": "async"})
        self.assertIn("sequence.too_many_steps", {f["rule_id"] for f in self._validate(ir)})
        ir = _ir(phases=None)
        for i in range(sequence.MAX_PARTICIPANTS):
            ir["nodes"].append({"id": f"n{i}", "label": f"svc-{i}", "role": "service"})
            ir["edges"].append({"id": f"y{i}", "source": "client", "target": f"n{i}", "type": "traffic",
                                "label": "call", "kind": "async"})
        self.assertIn("sequence.too_many_participants", {f["rule_id"] for f in self._validate(ir)})

    def test_message_on_a_band_border_is_an_error(self):
        ir = _ir()
        lay = sequence.layout(ir)
        lay.phase["p_miss"][1] = lay.msg["m3"]["y"] - 2
        found = validate.sequence_findings(ir, lay)
        self.assertIn(("sequence.message_on_band_border", "ERROR"),
                      {(f["rule_id"], f["severity"]) for f in found})

    def test_long_message_keeps_its_label_off_the_lifelines_it_passes(self):
        ir = _ir()
        lay = sequence.layout(ir)
        ir["edges"].insert(6, {"id": "far", "source": "gw", "target": "db", "type": "data", "label": "ping",
                               "kind": "async"})
        lay = sequence.layout(ir)
        m = lay.msg["far"]
        self.assertLess(m["label_x"], lay.cx["api"])      # in the gap beside its source
        self.assertGreater(m["label_x"], lay.cx["gw"])
        _edge(ir, "far")["label"] = "a label far too long to sit in the gap beside the gateway " * 2
        self.assertIn("sequence.label_over_lifeline", {f["rule_id"] for f in self._validate(ir)})

    def test_silent_participant_warns(self):
        ir = _ir()
        ir["nodes"].append({"id": "idle", "label": "idle-service", "role": "service"})
        self.assertIn("sequence.silent_participant", {f["rule_id"] for f in self._validate(ir)})


@unittest.skipUnless(HAVE_DEPS, "needs PyYAML and jsonschema")
class TestStepFlow(unittest.TestCase):
    SVG = '<svg xmlns="x"><g data-cell-id="m1"><path d="M 0 0 L 9 0"/></g></svg>'

    def test_messages_take_turns(self):
        out = export.stagger_steps(self.SVG, ["m1", "m2", "m8"])
        self.assertTrue(out.startswith('<svg xmlns="x"><style>@keyframes homelab-seq-step'))
        for cid in ("m1", "m2", "m8"):
            self.assertIn(f'g[data-cell-id="{cid}"] path,g[data-cell-id="step-{cid}"] ellipse', out)
        delays = [chunk.split("s ")[0] for chunk in out.split("linear -")[1:]]
        self.assertEqual(len(set(delays)), 3)  # each step its own slot in the cycle
        self.assertIn("prefers-reduced-motion: reduce", out)

    def test_nothing_to_do(self):
        self.assertEqual(export.stagger_steps(self.SVG, []), self.SVG)

    def test_only_marked_messages_take_part(self):
        self.assertEqual(export.step_ids(generate.build(_ir())), ["m1", "m2", "m8", "m9"])

    def test_top_down_diagram_has_no_steps(self):
        self.assertEqual(export.step_ids('<mxCell id="e1" style="flowAnimation=1;" edge="1"/>'), [])


if __name__ == "__main__":
    unittest.main()
