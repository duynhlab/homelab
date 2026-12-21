#!/usr/bin/env python3
"""Tests for generate.py (Diagram IR -> top-down .drawio).

Run: python3 -m unittest discover -s tests  (from the skill directory)
Needs Graphviz `dot`, PyYAML and jsonschema; each test class skips cleanly
without them. No network, no drawio binary.
"""
from __future__ import annotations

import copy
import glob
import os
import shutil
import sys
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(os.path.dirname(SKILL)))
sys.path.insert(0, os.path.join(SKILL, "scripts"))

try:
    import jsonschema  # noqa: F401
    import yaml  # noqa: F401
    import generate
    HAVE_DEPS = shutil.which("dot") is not None
except ImportError:
    HAVE_DEPS = False

BASE = {
    "diagram": {"id": "t", "title": "Test — fixture", "scope": "unit test", "question": "request-path", "level": "L2"},
    "layers": ["client", "edge", "apps", "data"],
    "boundaries": [{"id": "f_apps", "label": "Applications"}],
    "nodes": [
        {"id": "browser", "label": "Browser", "role": "external", "layer": "client"},
        {"id": "gw", "label": "Envoy Gateway", "role": "edge", "layer": "edge", "icon": "envoy"},
        {"id": "a", "label": "user-service", "role": "service", "layer": "apps", "parent": "f_apps"},
        {"id": "b", "label": "order-service", "role": "service", "layer": "apps", "parent": "f_apps"},
        {"id": "db", "label": "product-db", "role": "data", "layer": "data", "shape": "datastore"},
    ],
    "edges": [
        {"id": "e1", "source": "browser", "target": "gw", "type": "traffic", "protocol": "HTTPS"},
        {"id": "e2", "source": "gw", "target": "a", "type": "traffic"},
        {"id": "e3", "source": "gw", "target": "b", "type": "traffic"},
        {"id": "e4", "source": "a", "target": "db", "type": "data", "label": "SQL"},
        {"id": "e5", "source": "gw", "target": "db", "type": "dependency", "label": "skips a layer"},
    ],
}


def _ir(**changes) -> dict:
    ir = copy.deepcopy(BASE)
    for k, v in changes.items():
        ir[k] = v
    return ir


def _cells(xml: str) -> dict[str, ET.Element]:
    return {c.get("id"): c for c in ET.fromstring(xml).iter("mxCell")}


def _abs_y(cells, cid) -> float:
    c, y = cells[cid], 0.0
    while c is not None:
        g = c.find("mxGeometry")
        if g is not None and c.get("vertex") == "1":
            y += float(g.get("y", 0))
        c = cells.get(c.get("parent") or "")
    return y


@unittest.skipUnless(HAVE_DEPS, "needs graphviz dot, PyYAML and jsonschema")
class TestGenerate(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(generate.build(_ir()), generate.build(_ir()))

    def test_layers_run_top_down(self):
        cells = _cells(generate.build(_ir()))
        ys = [_abs_y(cells, n) for n in ("browser", "gw", "a", "db")]
        self.assertEqual(ys, sorted(ys))
        self.assertEqual(_abs_y(cells, "a"), _abs_y(cells, "b"))  # peers share a row

    def test_children_are_owned_by_their_frame(self):
        cells = _cells(generate.build(_ir()))
        self.assertEqual(cells["a"].get("parent"), "f_apps")
        self.assertIn("container=1", cells["f_apps"].get("style"))

    def test_routes_are_written_into_the_file(self):
        cells = _cells(generate.build(_ir()))
        e5 = cells["e5"]
        self.assertIn("exitX=", e5.get("style"))
        self.assertIsNotNone(e5.find("mxGeometry/Array"))  # skip-layer edge carries waypoints

    def test_legend_lists_only_used_roles_and_edges(self):
        cells = _cells(generate.build(_ir()))
        roles = {c[len("legend-role-"):] for c in cells if c.startswith("legend-role-") and not c.endswith("-text")}
        edges = {c[len("legend-edge-"):] for c in cells if c.startswith("legend-edge-") and not c.endswith("-text")}
        self.assertEqual(roles, {"external", "edge", "service", "data"})
        self.assertEqual(edges, {"traffic", "data", "dependency"})

    def test_planned_node_is_dashed(self):
        ir = _ir()
        ir["nodes"].append({"id": "p", "label": "search (planned)", "role": "service", "layer": "apps",
                            "parent": "f_apps", "status": "planned"})
        ir["edges"].append({"id": "e6", "source": "gw", "target": "p", "type": "traffic",
                            "status": "planned", "label": "route (planned)"})
        cells = _cells(generate.build(ir))
        self.assertIn("dashed=1", cells["p"].get("style"))
        self.assertIn("dashed=1", cells["e6"].get("style"))

    def test_notes_are_drawn_above_the_legend(self):
        cells = _cells(generate.build(_ir(notes=[{"id": "n1", "title": "Read me", "text": "one note"}])))
        self.assertLess(_abs_y(cells, "n1"), _abs_y(cells, "legend"))

    def test_rejects_planned_without_the_word(self):
        ir = _ir()
        ir["nodes"][2]["status"] = "planned"
        with self.assertRaises(generate.IRError) as cm:
            generate.build(ir)
        self.assertIn("house.planned_label", [p[0] for p in cm.exception.problems])

    def _problems(self, ir) -> list[str]:
        try:
            generate.build(ir)
        except generate.IRError as e:
            return [p[0] for p in e.problems]
        return []

    def test_reference_status_needs_its_own_word(self):
        # status: reference (research stage, AGENTS.md step 2) is drawn dashed and
        # must say 'reference'; saying only 'planned' is the wrong lifecycle word.
        ir = _ir()
        ir["nodes"][2]["status"] = "reference"
        ir["nodes"][2]["label"] += " · reference"
        cells = _cells(generate.build(ir))
        self.assertIn("dashed=1", cells[ir["nodes"][2]["id"]].get("style"))
        ir["nodes"][2]["label"] = ir["nodes"][2]["label"].replace("reference", "planned")
        self.assertIn("house.planned_label", self._problems(ir))

    def test_planned_status_no_longer_accepts_reference(self):
        ir = _ir()
        ir["nodes"][2]["status"] = "planned"
        ir["nodes"][2]["label"] += " · reference"
        self.assertIn("house.planned_label", self._problems(ir))

    def test_incidental_use_is_not_the_marker(self):
        cases = {"Unplanned outage": "planned", "User preferences": "reference",
                 "Reference data": "reference", "Foreign key reference": "reference",
                 "reference_id": "reference", "reference123": "reference"}
        for label, status in cases.items():
            ir = _ir()
            ir["nodes"][2]["status"] = status
            ir["nodes"][2]["label"] = label
            self.assertIn("house.planned_label", self._problems(ir), label)

    def test_marker_forms_accepted(self):
        for label in ("relay · reference", "fetch (reference)", "topic\nreference"):
            ir = _ir()
            ir["nodes"][2]["status"] = "reference"
            ir["nodes"][2]["label"] = label
            self.assertEqual(self._problems(ir), [], label)

    def test_mixed_markers_rejected(self):
        ir = _ir()
        ir["nodes"][2]["status"] = "reference"
        ir["nodes"][2]["label"] = "relay · planned · reference"
        self.assertIn("house.lifecycle_word", self._problems(ir))
        ir = _ir()
        ir["edges"][0]["status"] = "planned"
        ir["edges"][0]["label"] = "produce (planned) (reference)"
        self.assertIn("house.lifecycle_word", self._problems(ir))

    def test_protocol_only_reference_edge_has_no_marker(self):
        ir = _ir()
        ir["edges"][0]["status"] = "reference"
        ir["edges"][0].pop("label", None)
        ir["edges"][0]["protocol"] = "Kafka"
        self.assertIn("house.planned_label", self._problems(ir))

    def test_reference_legend_override(self):
        ir = _ir()
        ir["edges"][0]["status"] = "reference"
        ir["edges"][0]["label"] = "produce (reference)"
        ir["diagram"]["legend"] = {"edges": {"reference": "research path"}}
        cells = _cells(generate.build(ir))
        self.assertEqual(cells["legend-edge-reference-text"].get("value"), "research path")

    def test_reference_edge_needs_label_and_word(self):
        ir = _ir()
        ir["edges"][0]["status"] = "reference"
        ir["edges"][0]["label"] = "produce (planned)"
        self.assertIn("house.planned_label", self._problems(ir))
        ir["edges"][0]["label"] = "produce (reference)"
        cells = _cells(generate.build(ir))
        st = cells[ir["edges"][0]["id"]].get("style")
        self.assertIn("dashed=1", st)
        self.assertNotIn("flowAnimation", st)

    def test_lifecycle_research_rejects_planned(self):
        ir = _ir()
        ir["diagram"]["lifecycle"] = "research"
        ir["nodes"][2]["status"] = "planned"
        ir["nodes"][2]["label"] += " · planned"
        self.assertIn("house.lifecycle_word", self._problems(ir))
        ir["nodes"][2]["status"] = "reference"
        ir["nodes"][2]["label"] = ir["nodes"][2]["label"].replace("planned", "reference")
        self.assertEqual(self._problems(ir), [])

    def test_lifecycle_accepted_rejects_reference(self):
        ir = _ir()
        ir["diagram"]["lifecycle"] = "accepted"
        ir["nodes"][2]["status"] = "reference"
        ir["nodes"][2]["label"] += " · reference"
        self.assertIn("house.lifecycle_word", self._problems(ir))

    def test_legend_names_reference_and_keeps_planned_default(self):
        ir = _ir()
        ir["nodes"][2]["status"] = "reference"
        ir["nodes"][2]["label"] += " · reference"
        ir["edges"][0]["status"] = "reference"
        ir["edges"][0]["label"] = "produce (reference)"
        cells = _cells(generate.build(ir))
        self.assertIn("legend-role-reference", cells)
        self.assertIn("legend-edge-reference", cells)
        self.assertEqual(cells["legend-edge-reference-text"].get("value"), "reference path (dashed)")
        self.assertIn("dashed=1", cells["legend-role-reference"].get("style"))
        ir = _ir()
        ir["edges"][0]["status"] = "planned"
        ir["edges"][0]["label"] = "produce (planned)"
        cells = _cells(generate.build(ir))
        self.assertEqual(cells["legend-edge-planned-text"].get("value"), "planned path (dashed)")
        ir["diagram"]["legend"] = {"edges": {"planned": "planned hop"}}
        cells = _cells(generate.build(ir))
        self.assertEqual(cells["legend-edge-planned-text"].get("value"), "planned hop")

    def test_rejects_dangling_edge(self):
        ir = _ir()
        ir["edges"].append({"id": "bad", "source": "a", "target": "nope", "type": "data"})
        with self.assertRaises(generate.IRError) as cm:
            generate.build(ir)
        self.assertIn("connectivity.dangling_edge", [p[0] for p in cm.exception.problems])

    def test_rejects_unknown_role_via_schema(self):
        ir = _ir()
        ir["nodes"][0]["role"] = "sparkly"
        with self.assertRaises(generate.IRError) as cm:
            generate.build(ir)
        self.assertEqual(cm.exception.problems[0][0], "ir.schema")

    def test_datastore_logo_is_a_child_image(self):
        # draw.io paints no image= on cylinder3, so the logo is its own cell
        long_label = "product-db ×3 · sync any 1"  # wider than the 120 px floor
        base = _ir()
        base["nodes"][4]["label"] = long_label
        plain = _cells(generate.build(base))
        ir = copy.deepcopy(base)
        ir["nodes"][4]["icon"] = "postgresql"
        cells = _cells(generate.build(ir))
        logo, db = cells["db__logo"], cells["db"]
        self.assertEqual(logo.get("parent"), "db")
        self.assertTrue(logo.get("style").startswith("shape=image;"))
        self.assertIn("image=data:image/png,", logo.get("style"))
        self.assertIn("shape=cylinder3", db.get("style"))
        self.assertNotIn("image=", db.get("style"))
        self.assertIn("spacingLeft=42", db.get("style"))
        width = lambda c: float(c.find("mxGeometry").get("width"))
        self.assertGreater(width(db), width(plain["db"]))
        self.assertNotIn("db__logo", plain)

    def test_datastore_logo_passes_the_gates(self):
        # the logo is part of its cylinder: no orphan, overlap or frame finding
        ir = _ir()
        ir["boundaries"] = [{"id": "f_cluster", "label": "Kind cluster · homelab"},
                            {"id": "f_apps", "label": "Applications", "parent": "f_cluster"}]
        for n in ir["nodes"]:
            if n["id"] in ("gw", "db"):
                n["parent"] = "f_cluster"
        ir["nodes"][4]["icon"] = "postgresql"
        f = self._validate(ir)
        self.assertEqual([x for x in f if x["severity"] == "ERROR"], [])
        self.assertFalse([x for x in f if any(o.endswith("__logo") for o in x["objects"])])

    def test_rejects_duplicate_ids_across_kinds(self):
        ir = _ir()
        ir["edges"][0]["id"] = "gw"
        with self.assertRaises(generate.IRError) as cm:
            generate.build(ir)
        self.assertIn("structural.duplicate_id", [p[0] for p in cm.exception.problems])

    def _validate(self, ir):
        import tempfile
        import validate
        d = tempfile.mkdtemp()
        irp, drp = os.path.join(d, "t.ir.yaml"), os.path.join(d, "t.drawio")
        with open(irp, "w", encoding="utf-8") as fh:
            yaml.safe_dump(ir, fh)
        with open(drp, "w", encoding="utf-8") as fh:
            fh.write(generate.build(ir))
        return validate.validate(drp, irp)

    def _with_db(self, **db):
        ir = _ir()
        node = next(n for n in ir["nodes"] if n["id"] == "db")
        node.update(db)
        return {f["rule_id"] for f in self._validate(ir) if f["rule_id"] == "house.missing_logo"}

    def test_missing_logo_warns(self):
        self.assertEqual(self._with_db(label="Valkey :6379\ncache"), {"house.missing_logo"})

    def test_logo_present_passes(self):
        self.assertFalse(self._with_db(label="Valkey :6379\ncache", icon="valkey"))

    def test_icon_none_opts_out(self):
        self.assertFalse(self._with_db(label="Prometheus endpoint :9363", icon="none"))

    def test_product_named_on_a_later_line_is_not_asked(self):
        self.assertFalse(self._with_db(label="product-db\nPgBouncer pooler"))

    def test_unframed_platform_node_warns(self):
        f = self._validate(_ir())  # gw and db sit on the bare canvas
        flagged = {o for x in f if x["rule_id"] == "layout.unframed_node" for o in x["objects"]}
        self.assertEqual(flagged, {"gw", "db"})  # browser is external: allowed outside

    def test_cluster_frame_clears_unframed(self):
        ir = _ir()
        ir["boundaries"] = [{"id": "f_cluster", "label": "Kind cluster · homelab"},
                            {"id": "f_apps", "label": "Applications", "parent": "f_cluster"}]
        for n in ir["nodes"]:
            if n["id"] in ("gw", "db"):
                n["parent"] = "f_cluster"
        f = self._validate(ir)
        self.assertNotIn("layout.unframed_node", {x["rule_id"] for x in f})
        self.assertEqual([x for x in f if x["severity"] == "ERROR"], [])

    def test_frame_titles_follow_the_hierarchy(self):
        ir = _ir()
        ir["boundaries"] = [{"id": "f_cluster", "label": "Kind cluster · homelab"},
                            {"id": "f_ns", "label": "apps namespace", "parent": "f_cluster"},
                            {"id": "f_apps", "label": "Applications", "parent": "f_ns"}]
        for n in ir["nodes"]:
            if n["id"] in ("gw", "db"):
                n["parent"] = "f_cluster"
        cells = _cells(generate.build(ir))
        st = {f: cells[f].get("style") for f in ("f_cluster", "f_ns", "f_apps")}
        self.assertIn("fontSize=14;", st["f_cluster"])            # system boundary
        self.assertIn("align=left;", st["f_cluster"])
        self.assertIn("fontSize=11;", st["f_apps"])                # innermost frame
        self.assertIn("align=right;", st["f_apps"])
        self.assertIn("fontSize=11;", st["f_ns"])                  # holds a frame: stays left
        self.assertIn("align=left;", st["f_ns"])
        self.assertIn("fontSize=13;", cells["legend"].get("style"))  # the legend keeps its own size

    def test_animate_marks_primary_flow_only(self):
        ir = _ir()
        ir["diagram"]["animate"] = ["traffic"]
        ir["edges"].append({"id": "e6", "source": "gw", "target": "b", "type": "traffic",
                            "status": "optional", "label": "fallback"})
        ir["edges"][3]["animate"] = True  # e4 is data: per-edge override
        cells = _cells(generate.build(ir))
        self.assertIn("flowAnimation=1", cells["e1"].get("style"))
        self.assertIn("flowAnimation=1", cells["e4"].get("style"))
        self.assertNotIn("flowAnimation=1", cells["e5"].get("style"))   # dependency
        self.assertNotIn("flowAnimation=1", cells["e6"].get("style"))   # optional never moves
        self.assertIn("flowAnimation=1", cells["legend-edge-traffic"].get("style"))

    def test_edge_into_a_frame(self):
        ir = _ir()
        ir["edges"] = [e for e in ir["edges"] if e["id"] not in ("e2", "e3")]
        ir["edges"].append({"id": "e_all", "source": "gw", "target": "f_apps", "type": "traffic",
                            "label": "every app"})
        cells = _cells(generate.build(ir))
        self.assertEqual(cells["e_all"].get("target"), "f_apps")
        self.assertIn("entryY=0", cells["e_all"].get("style"))
        f = self._validate(ir)
        self.assertNotIn("connectivity.orphan_node", {x["rule_id"] for x in f})  # a, b reached via the frame
        self.assertEqual([x for x in f if x["severity"] == "ERROR"], [])

    def test_dot_failure_on_flat_labels_retries_without_them(self):
        from unittest import mock
        real, calls = generate.run_dot, []
        def flaky(src):
            calls.append(src)
            if len(calls) == 1:
                raise SystemExit("generate.py: dot failed: routesplines")
            return real(src)
        ir = _ir()
        ir["edges"].append({"id": "flat", "source": "a", "target": "b", "type": "traffic", "label": "same row"})
        with mock.patch.object(generate, "run_dot", side_effect=flaky):
            xml = generate.build(ir)
        self.assertEqual(len(calls), 2)
        self.assertIn('label="same row"', calls[0])
        self.assertNotIn('label="same row"', calls[1])
        self.assertIn('id="flat"', xml)

    def test_spline_parser_handles_multi_piece_splines(self):
        pts = generate._spline_points("e,10,20 1,2 3,4 5,6;s,7,8 9,10 11,12 13,14")
        self.assertEqual(pts[0], (1.0, 2.0))
        self.assertIn((13.0, 14.0), pts)

    def test_duplicate_yaml_key_is_refused(self):
        import tempfile
        fd, path = tempfile.mkstemp(suffix=".ir.yaml")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("layers: [a]\nnodes: []\nnodes: []\n")
        try:
            with self.assertRaises(yaml.YAMLError):
                generate.load_ir(path)
        finally:
            os.unlink(path)

    # ---- layer bands (IR `bands`)

    def _banded(self) -> dict:
        return _ir(bands=[
            {"id": "b_top", "layers": ["client", "edge"], "label": "Edge layer", "text": "public\nDNS, CDN"},
            {"id": "b_apps", "layers": ["apps"], "label": "Application layer", "text": "private subnets"},
            {"id": "b_data", "layers": ["data"], "label": "Data layer"},
        ])

    def _rect(self, cells, cid) -> list[float]:
        g = cells[cid].find("mxGeometry")
        return [float(g.get(k, 0)) for k in ("x", "y", "width", "height")]

    def test_no_bands_draws_none(self):
        cells = _cells(generate.build(_ir()))
        self.assertFalse([c for c in cells.values() if "band=1" in (c.get("style") or "")])

    def test_bands_sit_behind_everything_and_cover_their_layers(self):
        xml = generate.build(self._banded())
        ids = [c.get("id") for c in ET.fromstring(xml).iter("mxCell")]
        cells = _cells(xml)
        self.assertLess(ids.index("b_data"), ids.index("f_apps"))  # drawn first = bottom of the z-order
        for band, nodes in (("b_top", ("browser", "gw")), ("b_apps", ("a", "b")), ("b_data", ("db",))):
            x, y, w, h = self._rect(cells, band)
            for n in nodes:
                ny = _abs_y(cells, n)
                self.assertTrue(y <= ny and ny + float(cells[n].find("mxGeometry").get("height")) <= y + h,
                                f"{n} outside {band}")
        tops = sorted(self._rect(cells, b) for b in ("b_top", "b_apps", "b_data"))
        for upper, lower in zip(tops, tops[1:]):
            self.assertLess(upper[1] + upper[3], lower[1])  # bands never overlap

    def test_bands_leave_a_label_column(self):
        plain = _cells(generate.build(_ir()))
        cells = _cells(generate.build(self._banded()))
        self.assertGreaterEqual(float(cells["browser"].find("mxGeometry").get("x")),
                                float(plain["browser"].find("mxGeometry").get("x")) + generate.BAND_GUTTER - 1)
        label = cells["b_top-label"]
        self.assertTrue(label.get("style").startswith("text;"))
        self.assertIn("<b>Edge layer</b><br>public<br>DNS, CDN", label.get("value"))

    def test_rejects_bad_bands(self):
        for bands, rule in (
            ([{"id": "x", "layers": ["nope"], "label": "X"}], "structural.unknown_layer"),
            ([{"id": "x", "layers": ["client", "apps"], "label": "X"}], "structural.band_not_contiguous"),
            ([{"id": "x", "layers": ["edge"], "label": "X"}, {"id": "y", "layers": ["edge"], "label": "Y"}],
             "structural.band_overlap"),
        ):
            with self.subTest(rule=rule), self.assertRaises(generate.IRError) as cm:
                generate.build(_ir(bands=bands))
            self.assertIn(rule, [p[0] for p in cm.exception.problems])

    def test_banded_diagram_passes_the_gates(self):
        f = self._validate(self._banded())
        self.assertEqual([x for x in f if x["severity"] == "ERROR"], [])
        self.assertFalse([x for x in f if any(o.startswith("b_") for o in x["objects"])])

    def test_repo_diagrams_match_their_ir(self):
        """Every committed .drawio with an IR beside it is exactly that IR's output."""
        irs = sorted(glob.glob(os.path.join(REPO, "docs", "**", "*.ir.yaml"), recursive=True))
        self.assertTrue(irs, "no .ir.yaml under docs/")
        for path in irs:
            with self.subTest(ir=os.path.relpath(path, REPO)):
                with open(path[: -len(".ir.yaml")] + ".drawio", encoding="utf-8") as fh:
                    self.assertEqual(generate.build(generate.load_ir(path)), fh.read(),
                                     "stale: run generate.py on this IR")

    def test_repo_edges_stay_in_their_frames(self):
        """No generated edge leaves the frame around both its ends, rides a
        frame border, or runs a few px beside another edge."""
        import validate
        irs = sorted(glob.glob(os.path.join(REPO, "docs", "**", "*.ir.yaml"), recursive=True))
        for path in irs:
            with self.subTest(ir=os.path.relpath(path, REPO)):
                found = {f["rule_id"] for f in validate.validate(path[: -len(".ir.yaml")] + ".drawio")}
                self.assertFalse(found & {"geometry.edge_leaves_frame", "geometry.edge_on_frame_border",
                                          "geometry.lanes_too_close"}, found)

    def test_repo_product_boxes_carry_their_logo(self):
        """Every generated box that names one catalogued product carries its
        logo, or opts out with `icon: none`."""
        import validate
        irs = sorted(glob.glob(os.path.join(REPO, "docs", "**", "*.ir.yaml"), recursive=True))
        for path in irs:
            with self.subTest(ir=os.path.relpath(path, REPO)):
                found = [f["objects"] for f in validate.validate(path[: -len(".ir.yaml")] + ".drawio", path)
                         if f["rule_id"] == "house.missing_logo"]
                self.assertFalse(found)


if __name__ == "__main__":
    unittest.main()
