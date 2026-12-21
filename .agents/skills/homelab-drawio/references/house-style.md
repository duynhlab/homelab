# Homelab Draw.io house style

The visual language every homelab `.drawio` follows. The goal is one system: a
Draw.io diagram and the Mermaid diagram beside it use the **same semantic
colours**, so a reader learns the palette once. The machine-readable source is
[`../assets/homelab.json`](../assets/homelab.json); this file explains how to
apply it. When they disagree, the JSON wins — and the JSON must track the Mermaid
`classDef` block in [AGENTS.md § Diagram workflow](../../../../AGENTS.md#diagram-workflow)
(step 4).

## Semantic palette

Each role carries a fill, a stroke, and the font colour that stays legible on
that fill — all three copied from the AGENTS.md `classDef` verbatim.

**v2 soft tints (2026-09-28).** A light fill, the role hue on the stroke, dark
text. v1 filled boxes with the saturated role colour and white text; on a
30-box canvas that read as a wall of colour. Every role now clears **7:1** text
contrast and **3:1** stroke contrast against white (WCAG formula), so the
diagram stays legible printed, projected or in a dark-mode viewer that keeps
the image as-is. `validate_house.py` warns on a v1 fill, white text on a content
box, or a drop shadow.

| Role | Fill | Stroke | Font | Use for |
|---|---|---|---|---|
| `edge` | `#DBEAFE` | `#2563EB` | `#1E3A8A` | Envoy Gateway, ingress, the edge |
| `service` | `#CFFAFE` | `#0891B2` | `#164E63` | platform / app services |
| `worker` | `#FEF3C7` | `#D97706` | `#78350F` | Temporal workers, async processors |
| `platform` | `#EDE9FE` | `#7C3AED` | `#4C1D95` | control-plane controllers (Flux, KEDA, operators) |
| `data` | `#DCFCE7` | `#16A34A` | `#14532D` | datastores (Postgres, Valkey, ClickHouse, buckets) |
| `external` | `#F1F5F9` | `#64748B` | `#334155` | third-party / off-platform |
| `metric` | `#FFE8CC` | `#E8590C` | `#111111` | observability: metrics (VictoriaMetrics) |
| `log` | `#D3F9D8` | `#2F9E44` | `#111111` | observability: logs (VictoriaLogs) |
| `trace` | `#C5F6FA` | `#0C8599` | `#111111` | observability: traces (VictoriaTraces) |
| `profile` | `#F3D9FA` | `#9C36B5` | `#111111` | observability: profiles (Pyroscope) |
| `collector` | `#E0F2FE` | `#1971C2` | `#0C4A6E` | observability: collectors (Vector, OTel) |
| `planned` | `#FFFFFF` | `#64748B` | `#475569` | not-yet-deployed — **always dashed** |

Do not invent decorative per-node colours, and never rely on colour alone to
carry meaning (label the state too).

## Shapes

- **Card** (a component): the `shapes.card` prefix — rounded, no shadow,
  `strokeWidth=1.5`, wrap. With a logo it becomes a `shape=label` (logo left, text right); the
  `icon_style.py` output already encodes this.
- **Container / domain frame**: the `shapes.container` prefix — rounded, top-
  aligned title, no shadow, and `container=1`. A frame groups; it never carries a
  logo.

  `container=1` is load-bearing. A frame must **own** its children, so that
  moving the frame moves them and the "no logo on a grouping frame" check has
  something to fire on — a styled rectangle that merely sits behind its boxes
  looks identical and does neither. Two consequences when you author one:

  - Set each child's `parent` to the frame id, and write its `mxGeometry`
    **relative to the frame origin** (child abs x − frame x).
  - Edges stay on the root layer even when both endpoints are inside frames;
    Draw.io resolves them from `source`/`target`.

  For an untitled, invisible grouping, Draw.io's own mechanism is the `group;`
  style instead — use it only when the group needs no label.
- **Datastore**: `shape=cylinder3` (`shapes.datastore`), always the `data` role.
  A datastore with an `icon` keeps the cylinder and gets its logo as a child
  `shape=image` cell named `<id>__logo` (draw.io ignores `image=` on
  `cylinder3`); the label moves right to clear it. The validators treat that
  cell as part of the cylinder, not as a node or a frame.

Fonts: **Helvetica** everywhere (web-safe, resolves locally, so SVG export needs
no embedded font). macOS ships Helvetica;
Linux has none and fontconfig substitutes a metric-compatible clone (Nimbus Sans
from `fonts-urw-base35`, or Liberation Sans), so a label measures the same on
both and the style never needs a per-OS font. `doctor.py` reports the
substitute; a non-metric fallback such as DejaVu Sans is wider and can overflow
a box.

Text has one hierarchy, largest first, so a reader finds the diagram, then the
system, then the group, then the thing (`frame.titles` in the preset):

| Text | Size | Weight / colour | Place |
|---|---|---|---|
| Diagram title | 18 | bold, `#1E293B` | top of the canvas |
| Scope line | 12 | regular, `#475569` | under the title |
| System boundary (the outermost frame) | 14 | bold, `#1E293B` | top-left |
| Inner frame (namespace, domain, build) | 11 | bold, muted `#64748B` | **top-right**; top-left when it holds frames itself |
| Card name / body | 11 | first line bold / regular | inside the card |
| Edge label | 10 | regular, `#334155` | on the edge |

An inner frame's title sits top-right because primary flows enter a frame from
above near its middle and left; a frame that holds frames keeps its title
top-left so two titles never stack in one corner. Routing and label placement
read each title's real size and side, and so does `validate.py`.

Frames (domain groups and the legend) are neutral: `fillColor=#F8FAFC;
strokeColor=#CBD5E1` (`frame` in the preset), and the legend keeps
`fontColor=#334155;fontSize=13;fontStyle=1`. A frame never takes a role colour.

## Edges

Colour the edge by what flows, matching the node palette:

| Role | Meaning |
|---|---|
| `request` (blue) | request / control flow |
| `storage` (green) | reads/writes to a datastore |
| `scaling` (amber) | autoscaling / capacity signal |
| `planned` (slate, dashed, open arrow) | planned, reference or optional path |

Solid = a current path. Dashed = optional, planned, reference, or a documented
exception — and a dashed edge must carry a label saying which. A planned or
reference edge's label carries its status as a lifecycle marker: the word as its own segment of a line — `search (planned)`, `relay · reference`, or a line that is only the word. Prose such as `planned route`, `Reference data` or `reference_id` is not a marker, and a label may not carry both words (same rule as nodes).

Moving dashes are not a dashed edge. An animated edge (`flowAnimation`, see
[Flow animation](#flow-animation-flowanimation1)) is a current path whose dashes
travel to mark the primary flow; its style has no `dashed=1`. The static PNG
draws those moving dashes as a plain dash pattern, so in a PNG the legend sample
is what tells the two apart: a planned, reference or optional edge is slate, has an open
arrow and is labelled, while an animated edge keeps its type's colour.

### Relationship types

An IR edge carries one of eight types (`assets/homelab.json` → `edges`). Each
colour reuses the stroke of the node role it most often touches, so the palette
stays one system:

| Type | Colour / head | Means | Label with |
|---|---|---|---|
| `traffic` | edge blue, filled head | a runtime request | the protocol or route: HTTPS, HTTPRoute, gRPC |
| `data` | data green | reads / writes a store, or a store read by a viewer | what is read: SQL, cache-aside, queried |
| `control` | platform violet | reconciles / manages / releases | the verb: manages, syncs Secrets |
| `dependency` | slate, open head | needs, without a runtime flow | why: depends on, skips a layer |
| `event` | worker amber, hollow head | asynchronous message or signal | the queue or event |
| `replication` | data green, thick | a store copying to a store | the mechanism: WAL, DR replica |
| `trust` | edge navy, open circle at the relying party | authentication / authorization | the artefact: JWKS, OIDC |
| `telemetry` | collector blue, or the signal's colour with `signal:` | logs / metrics / traces / profiles | the protocol: OTLP/HTTP, scrape |

`request` / `storage` / `scaling` remain for hand-authored diagrams. The
`planned` edge style is what a `status: planned` edge of any type becomes.

Edges are drawn at `strokeWidth=1` (solid and dashed alike) and `replication`
at `1.5`, one step lighter than the cards' `1.5` border, so the boxes carry the
structure and dense views stay readable (owner, 2026-10-19).

## Top-down layout

The default for every generated diagram (`scripts/generate.py`), and the
shape to aim for when hand-editing one:

- **Tiers run top to bottom** in the order a request meets them: users → edge
  → platform / applications → data. One IR `layer` is one row, and the primary
  flow reads down the page.
- **Peers sit side by side**, one row per tier: replicas, workers, pipelines,
  stores.
- **The outermost frame is the system boundary.** Everything the platform runs
  sits inside one frame named for the cluster (`Kind cluster · homelab`), and
  the domain frames nest inside it. Only off-platform parties stand outside:
  the browser, Git, the local registry container, a third-party API (role
  `external`). A reader then sees at once what is ours and what is not.
  The same holds for Mermaid: one `subgraph` for the cluster, the others
  nested in it, styled so it stands out from the nested subgraphs'
  default fill:
  `style Cluster fill:#f1f5f9,stroke:#64748b,stroke-width:2px,color:#1e293b`.
  A near-white fill with a light stroke disappears on GitHub. `validate.py --ir` warns on a platform node left outside
  (`layout.unframed_node`).
- **Boundaries nest** (cluster → domain → group). A frame owns its boxes, and a
  frame is never used for decoration.
- **Orthogonal edges only.** A horizontal run belongs in the channel between two
  tiers, never through a box. Each run gets its own lane, at least 14px from
  the next; a gutter too narrow for its lanes grows, so frames move apart
  rather than squeeze edges together.
- **An edge stays in its frame.** An edge between two boxes of one frame runs
  inside that frame (a loop between peers runs under them, above the frame's
  bottom border), and no run rides a frame border. Keep `via` points inside
  that frame too.
- **Labels sit on a vertical run**, where they do not collide. Never on a box,
  on another label, or over a frame title.
- **When it gets crowded:**
  1. split into two views;
  2. collapse repetition into one box;
  3. re-tier or reorder;
  4. only then shrink text or boxes, and never under 10px.

The generator implements these; `validate.py` checks them
([`quality-gates.md`](quality-gates.md)).

### Layer bands

Layer bands (IR `bands`) are background, not frames: full canvas width, an
alternating neutral fill (`#F1F5F9` / `#F8FAFC`), `strokeColor=#CBD5E1`, and
`band=1` in the style so the gates skip them. Their label sits in a 220 px
column the generator keeps free of boxes. A band never takes a role colour.

### Sequence view

A sequence view is mostly lines, so everything that is not a message stays
quiet.

| Element | Style |
|---|---|
| Participant box | the role card and its logo, with a 1 px border |
| Tier frame | no fill (the phase bands show through), 1 px `#CBD5E1` border; titles follow the frame hierarchy |
| Lifeline | 0.75 px dashed `#94A3B8` |
| Activation bar | 8 px wide, the participant's role fill and stroke |
| Message | a straight run in the relationship type's colour, label above the line |
| `call` / `self` | solid, filled arrow |
| `return` | dashed, open arrow |
| `async` | solid, open arrow |
| Step badge | 14 px white circle in the message's colour, on the line at its source end |
| Message `note` | 9 px italic `#64748B`, under the line |
| Phase band | full width, alternating neutral fill, no border, a 3 px gap to the next band; bold label in a column left of the participants |

Draw order, back to front: phase bands, tier frames with their participant
boxes, lifelines, activation bars, messages, step badges, notes, legend.

A message never takes `flowAnimation`: moving dashes would make a call read
as a return. The flow is told in the SVG instead, where each message whose
type is in `diagram.animate` is drawn heavier for 0.9 s, in step order, and
the cycle repeats. A reader who prefers reduced motion gets a still picture.

### Flow animation (`flowAnimation=1`)

Moving dashes along a connector mark the diagram's **primary** flow and its
direction. In an IR, name the edge types that move in `diagram.animate`
(`animate: true|false` overrides one edge); the generator appends
`flowAnimation=1;` and animates the matching legend sample too. By hand, append
`;flowAnimation=1;` or use the `request_animated` preset role.

**The rule: what flows moves, what governs stays still.** Requests (`traffic`),
reads and writes (`data`), WAL and backups (`replication`), task queues
(`event`) and logs / metrics / traces (`telemetry`) are things travelling, so
they animate. `control`, `trust` and `dependency` edges say who manages,
authenticates or needs whom; they stay still, and that stillness is what makes
the moving flow readable. The exception is a graph whose question *is* the
control edges (a delivery graph): there they are the flow.

| Diagram | Moves (`diagram.animate`) | Stays still |
|---|---|---|
| request path (platform/topology) | `traffic`, `data`, `telemetry` | JWKS (trust), manages / syncs Secrets (control) |
| signal flow (observability/signal-flow) | `telemetry` | Grafana queries, cold tier (data) |
| delivery (observability/delivery) | `control` (every wave) | — |
| database paths (databases/topology) | `data`, `replication` | manage, rotate (control), migrations (dependency) |
| NetworkPolicy data tier (security/network-policies) | `data`, `telemetry`, `traffic` | operator, rotation, floci (control) |
| NetworkPolicy app mesh (security/app-mesh) | `traffic` (every allow) | — |
| work layer (workflows/temporal-keda) | `traffic`, `event`, `data` | rollout, scaling (control), backlog reads (dependency) |

- **It moves in the SVG, on GitHub too.** Checked 2026-09-28 by rendering a
  pushed branch with a real browser: GitHub shows a Draw.io SVG in an `<img>`
  with its HTML labels and running animation, and it follows the reader's dark or
  light theme. So pages embed the SVG and link the PNG. The PNG is static and
  draws the moving dashes as a plain dash pattern.
- **Never let the meaning depend on motion.** Edge type is still carried by
  colour, head and label; the motion only says "this is the flow to follow".
- **Something must stay still.** A planned, reference or optional edge never animates,
  because moving dashes would read as flow. `validate.py` warns
  (`house.animation_overuse`) when every kind of edge moves; a graph with one
  kind of edge, like a delivery graph, may move entirely.

## Applying it

- Logo box: `python3 scripts/icon_style.py style <name> --role <role>` →
  paste as the cell `style`.
  One box holds one product, or one logo family
  ([`icons.md`](icons.md#rules-that-keep-the-catalog-honest)).
- Plain box (no catalogued logo): use `plain_style` / `shapes.card` from the
  preset with the role's fill/stroke/font.
- **Not-deployed boxes must carry `dashed=1;` in the style as well as their
  marker in the label** — "planned" for an accepted design, "reference" for one
  still in research, as its own segment of a line — both halves, per
  [AGENTS.md § Diagram workflow](../../../../AGENTS.md#diagram-workflow) step 5.
  `icon_style.py style --role planned` adds `dashed=1` for you; `plain_style` is
  a raw template, so add it by hand there. `validate_house.py` errors on a
  planned-styled box whose label says neither word, and warns on a label that
  says either word without the dash.
- Every diagram carries its own **legend** (a small box mapping the roles it
  uses). `validate_house.py` warns when one is missing.

## Legend snippet

A minimal legend box lists only the roles the diagram actually uses, one line
each, coloured swatch + label — so the diagram and the prose beside it read as
one system.
