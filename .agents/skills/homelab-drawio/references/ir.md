# Diagram IR — the source a diagram is generated from

A homelab Draw.io diagram is written as a small YAML model, the **IR**, and
`scripts/generate.py` projects it into the `.drawio`. The IR says *what* is on
the diagram — boxes, frames, relationships, tiers — and never *where*. Layout is
the generator's job, so a change to the platform is a one-line IR edit instead
of an afternoon of nudging coordinates, and the same IR always gives the same
file.

The IR is the **plan phase made executable**. Everything you would decide before
drawing — the question, the level, the boundaries, the components, what flows
between them, the tier each sits in, which rules must hold — is a field here.
Filling it in is the plan; generating it is the drawing.

The schema is [`../schema/diagram-ir.schema.json`](../schema/diagram-ir.schema.json).
The committed examples live under `docs/architecture/<domain>/*.ir.yaml`; `docs/architecture/README.md` lists them.

## Shape

```yaml
diagram:
  id: topology                    # Draw.io <diagram id>, stable
  title: "duynhlab homelab — Request-path topology"
  scope: "What this covers, and what it leaves to another diagram."
  question: request-path          # one of the five in diagram-types.md
  level: L2                       # L0-L5, diagram-types.md
  pin_order: true                 # optional, see Ordering
  legend:                         # optional wording overrides
    roles: {data: "SQL / object store"}
    edges: {control: "releases (the target's dependsOn)"}
  assumptions: ["..."]            # plan notes; not drawn

layers: [client, edge, apps, workflow, pooling, data]   # top of canvas first

boundaries:                       # frames; may nest via parent
  - {id: f_cluster, label: "Kind cluster · homelab"}      # the system boundary
  - {id: f_apps, label: "Applications", parent: f_cluster}

nodes:
  - {id: browser, label: "Browser", role: external, layer: client}   # outside: no parent
  - {id: envoy, label: "Envoy Gateway\ngateway.duynh.me", role: edge, layer: edge, parent: f_cluster, icon: envoy}
  - {id: svc, label: "10 Go services", role: service, layer: apps, parent: f_apps, icon: go}
  - {id: db, label: "product-db\nHA + DR replica", role: data, layer: data, parent: f_cluster, shape: datastore}
  - {id: search, label: "search (planned)", role: service, layer: apps, parent: f_apps, status: planned}

edges:
  - {id: e1, source: envoy, target: svc, type: traffic, label: HTTPRoute}
  - {id: e2, source: svc, target: db, type: data, protocol: SQL}
  - {id: e3, source: svc, target: otel, type: telemetry, signal: trace}

notes:                            # reading notes under the diagram
  - {id: note, title: "Retention", text: "..."}

tests:                            # architecture rules to enforce
  - {rule: no-public-datastore}
```

| Field | Rule |
|---|---|
| `label` | `\n` breaks the line; the first line is the name and is drawn bold. Keep a line under 48 characters. |
| `role` | One of the twelve palette roles ([house-style.md](house-style.md#semantic-palette)). |
| `layer` | Every node sits in one tier. Peers in a tier share a row. |
| `parent` | A boundary id. The frame owns the box (`container=1`), so moving it moves them. Every platform node has one: the canvas root is only for `external` nodes, and the outermost boundary is the cluster. |
| `icon` | A catalogue name ([icons.md](icons.md)). On a card the logo sits in the style; on a `datastore` cylinder the generator draws it as a child image cell (`<id>__logo`), because draw.io paints no `image=` on `cylinder3`. `none` keeps a box that names a product without being it plain (`house.missing_logo` skips it). |
| `status: planned` / `status: reference` | Not deployed. `planned`: the design record is accepted; `reference`: it is still research (AGENTS.md step 2). Both draw dashed, and the label must carry a lifecycle marker: the word as its own segment of a line — `search (planned)`, `relay · reference`, or a line that is only the word. Prose such as `planned route`, `Reference data` or `reference_id` is not a marker, and a label may not carry both words. The legend lists each with its own line; `legend.roles.<status>` and `legend.edges.<status>` rename them. |
| `diagram.lifecycle` | Optional, `research` or `accepted`. A research view may mark what is not deployed only `reference`, an accepted one only `planned` (`house.lifecycle_word`). |
| edge `type` | One of eight relationship types ([house-style.md](house-style.md#relationship-types)). |
| edge `status` | `planned`, `reference` or `optional` draws it dashed, and it must then carry a label; `planned` and `reference` also need their marker; a protocol alone is not one. |
| edge `signal` | Telemetry only: colour by metric / log / trace / profile. |
| `diagram.animate`, edge `animate` | Edge types whose dashes move in the SVG: the primary flow, meaning what travels (`traffic`, `data`, `replication`, `event`, `telemetry`), never what governs. `animate: true/false` overrides one edge; planned, reference and optional edges never move ([house-style.md](house-style.md#flow-animation-flowanimation1)). |
| edge `target` = a boundary | One arrow that means "every box in this frame" (e.g. the gateway's :8080 allow into every fenced namespace). It ends on the frame's top border, clear of its title, and counts as reaching every box inside. Use it instead of fanning the same edge out to each box. |
| edge `via`, `label_pos` | Escape hatches: absolute waypoints, or a label position from -1 (source) to 1 (target). |

### Layer bands

`bands` (top-down views only) paints a full-width background band behind a run
of contiguous layers, with a label column on the left:

```yaml
bands:
  - {id: b_edge, layers: [client, edge], label: "Edge layer", text: "public entry"}
  - {id: b_apps, layers: [apps], label: "Application layer"}
```

A band is background: frames, boxes and edges sit on top of it, and the gates
skip it. A layer belongs to at most one band, and a band's layers are
contiguous and in `layers` order. Use bands for a layer-by-layer platform
view; leave them out everywhere else.

### Sequence view

`question: sequence` changes what the fields mean. There are no `layers`, no
`bands` and no `tests`, and **no coordinate anywhere**: order is the layout.

```yaml
diagram: {id: cache-miss, title: "...", scope: "...", question: sequence, level: L3, animate: [traffic, data]}

boundaries:
  - {id: f_cluster, label: "Kind cluster · homelab"}
  - {id: f_svc, label: "Service", parent: f_cluster}
  - {id: f_data, label: "Data", parent: f_cluster}

nodes:                            # participants, left to right in this order
  - {id: browser, label: "Browser", role: external}
  - {id: api, label: "product-service", role: service, icon: go, parent: f_svc}
  - {id: cache, label: "Valkey", role: data, icon: valkey, parent: f_data}

edges:                            # messages, top to bottom in this order
  - {id: m1, source: browser, target: api, type: traffic, label: "GET /products/{id}"}
  - {id: m2, source: api, target: cache, type: data, label: "GET product:{id}", note: "TTL 10 m"}
  - {id: m3, source: cache, target: api, type: data, label: "nil (miss)", kind: return, reply_to: m2}
  - {id: m4, source: api, target: browser, type: traffic, label: "200", kind: return, reply_to: m1}

phases:                           # bands over consecutive messages, in order
  - {id: p_req, label: "Request", from: m1, to: m1}
  - {id: p_miss, label: "Cache miss", from: m2, to: m3}
```

| Field | Rule |
|---|---|
| `nodes` | Participants, drawn left to right in IR order. No `layer`, no `shape`. Participants of one frame are listed next to each other. |
| `boundaries` | Tier frames around participants and their lifelines. They nest as usual. |
| `edges` | Messages, drawn top to bottom in IR order and numbered 1..n. A `label` is required. `type` gives the colour, as in every diagram. |
| edge `kind` | `call` (default, solid, filled arrow), `return` (dashed, open arrow), `async` (solid, open arrow: nothing comes back), `self` (a step a participant takes alone; `source` = `target`). |
| edge `reply_to` | Required on a `return`: the earlier `call` it answers. The pair draws an activation bar on the callee, from the call to the return. |
| edge `note` | One short line under the message (a TTL, a mode, a condition). |
| `phases` | `from` and `to` are message ids. Phases are listed in message order and never share a message. A message may sit outside every phase. |
| `diagram.animate` | The message types that take a turn in the SVG: each is drawn heavier for a moment, in step order. The `.drawio` and the PNG stay still. |

Derived, never written: column spacing (wide enough for the longest label
between two lifelines), step numbers, activation bars, band heights and the
canvas size.

`generate.py` refuses an IR with any of these wrong, before it draws anything:
- an unknown role or type;
- a dangling edge;
- a parent cycle;
- a planned or reference box without its own word ("planned" / "reference"), or the other lifecycle's word in a view that declares `lifecycle`;
- a duplicate id across nodes, edges, frames, notes, bands and phases;
- a band on an unknown layer, on layers that are not contiguous, or on a layer
  another band holds;
- in a sequence view: a `return` without an earlier `call` in `reply_to`, or one
  that does not run back to its caller; a call answered twice; a `self` message
  whose ends differ; phases that overlap or are out of message order; a frame
  whose participants are not adjacent.

## How it is laid out

- **Top-down.** One rank per `layer`, in list order, so the primary flow reads
  down the page and peers sit side by side. Put the tier that *starts* the
  journey first: users, then edge, platform, applications, data.
- **Graphviz `dot` places the boxes.** Boundaries are nested clusters, and dot
  orders peers to reduce crossings.
- **Edges are routed by `generate.py`, not Draw.io.**
  - The gap between two tiers is a *channel*, and each horizontal run in a
    channel gets its own lane.
  - Ports are spread along the side an edge leaves from, ordered by where it goes.
  - An edge that skips a tier passes that tier through the free slot dot kept for
    it.
  - The route is written into the file, so `validate.py` checks the path a reader
    will actually see.
- **Labels are placed**, not left at the path's middle. Each label goes on its
  edge's longest vertical run, then on any other run long enough for it. It
  avoids boxes, frame titles and labels placed before it.
- **Title, scope, notes and legend are generated.** The legend lists only the
  roles and edge types this IR uses.

### Ordering

By default dot orders each tier to minimise crossings, which is usually the
better picture. Set `diagram.pin_order: true` when a reading order matters more
than one crossing. The generator then starts from the IR's order and all but
switches off dot's reordering.

A flat edge between two peers still decides their order: its source goes left.
List the nodes of one boundary together, or the frame cannot be contiguous.

Neither option is always right, and even unpinned the IR's order is dot's
starting point. `validate.py` counts crossings, so measure a few orderings and
both settings. On 2026-09-28, after the cluster frame was added:
- the topology read best unpinned (5 crossings);
- the signal-flow and delivery diagrams read best pinned (10 and 5).

Re-measure after a structural change such as a new frame: the best setting
moved for all three.

## When the picture is wrong

Fix it in the IR, regenerate, re-validate. In order of preference:

1. **Split the view.** More than one question, or more than ~25 boxes, is two
   diagrams.
2. **Re-tier.** A node in the wrong layer causes long upward edges and
   crossings. Moving it one tier is usually the whole fix.
3. **Reorder peers**, then use `pin_order`.
4. **Collapse repetition.** Ten services that behave alike are one box whose
   label says ten.
5. **Only then** use `via` or `label_pos` for a single edge.

Hand-editing the generated `.drawio` is not a fix. `validate.py --ir` fails a
file that no longer matches its IR (`structural.stale_projection`), and the next
regeneration would silently undo the edit anyway.

## Diagrams without an IR

A `.drawio` authored by hand before this pipeline, or one that needs free-form
geometry the IR cannot express, stays hand-edited. `validate.py` still runs
every gate except the architecture rules and the stale check. Its edges are
checked only where their path is in the file (waypoints or ports); the rest are
reported once as `geometry.route_unknown`.
