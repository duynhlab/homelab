# Homelab Draw.io icon catalog

Curated logos for deployed products and explicitly labelled RFC/ADR candidates,
embedded as PNG data URIs. Catalog membership does not establish deployment. The catalog
is [`../assets/icons/manifest.json`](../assets/icons/manifest.json); every entry
records its source URL, license, byte size, and SHA-256. Emit a ready style with
`icon_style.py`; do not hand-roll a data URI.

## Resolve an icon before writing the box

Stop at the first hit:

| # | Source | How |
|---|---|---|
| 1 | the catalog (`assets/icons/`) | `python3 scripts/icon_style.py style <name> --role <role>` |
| 2 | CNCF Artwork (a CNCF project not yet catalogued) | **list** `projects/<slug>/icon/color/` (filenames are not slugs — ESO ships `eso-icon-color.svg`), fetch the colour SVG, `rsvg-convert -w 64 -h 64`, add it |
| 3 | simple-icons (brand, CC0) | `https://cdn.simpleicons.org/<slug>` → rasterise, add |
| 4 | project brand repo | fetch the official mark, rasterise, add |
| 5 | none | a clean plain box — the honest fallback, only after 1–4 miss |

**Rasterising without librsvg.** `rsvg-convert` is the default. A box without it
(Ubuntu before `sudo apt install librsvg2-bin`) can use the headless Chrome that
`agent-browser`/`mmdc` already need — keep the aspect with `object-fit: contain`
and a transparent background:

```bash
T=$(mktemp -d); cp mark.svg "$T/"
printf '<img src="mark.svg" style="width:64px;height:64px;object-fit:contain;display:block">' > "$T/i.html"
google-chrome --headless=new --no-sandbox --hide-scrollbars --default-background-color=00000000 \
  --window-size=64,64 --screenshot="$T/mark.png" "file://$T/i.html"
```

Context7 serves library *documentation*, not logo files — use it to confirm a
product's current name or version, and take the mark itself from sources 2–4.

Reaching step 5 is fine; skipping to it without trying 1–4 is the failure to
avoid.

**The gate.** For a generated diagram, `validate.py --ir` warns
(`house.missing_logo`) when a box's **first label line** names exactly one
catalogued product (`RustFS bucket`, `Valkey :6379`, `CNPG Pooler (PgBouncer)`)
and the node sets no `icon`. Set `icon: <name>`, or `icon: none` when the box
names a product without being it (`Prometheus endpoint :9363` is a ClickHouse
port). A product named only on a later line, or a box naming several, is not
asked. A product missing from the catalogue cannot be asked for: add it first.
`icon_style.py audit <dir>` remains the manual sweep for hand-drawn diagrams,
grouped by which source would supply each logo.

## In the catalog

`edge`/`platform`/`data`/observability roles below are the *typical* role for
that product; pass whatever `--role` the box actually plays.

Kubernetes, Flux, Helm, OpenTelemetry, cert-manager, Kyverno, KEDA,
CloudNativePG, External Secrets Operator, Strimzi (CNCF Artwork, colour); Grafana,
Keycloak, Go, PostgreSQL, ClickHouse, Temporal, Envoy, VictoriaMetrics, OpenBao,
Apache Kafka (simple-icons); Valkey (valkey.io brand mark), PgDog (project brand, logomark
cropped from the lockup), PgBouncer (pgbouncer.org project SVG), PeerDB
(PeerDB-io organisation mark, separated from its dark tile). Run `icon_style.py list` for the exact names and aliases.

**Aliases:** `victorialogs` and `victoriatraces` → the VictoriaMetrics mark (one
company, one logo); `postgres`→`postgresql`, `eso`→`external-secrets`,
`otel`→`opentelemetry`, `k8s`→`kubernetes`.

## Additional marks and search outcomes

Tailscale, Cloudflare, React, Talos, Cilium, Ceph and Prometheus use
Simple Icons. RustFS uses its official site favicon, legible at 24px. Vector uses its official project SVG; Sloth uses the PNG linked
from its project README. Pyroscope uses the Grafana project mark already in the
catalog. Exact sources and checksums live in `manifest.json`.

Record an exhausted search in `none` and an unfinished search in `follow_up`.
Revisit a prior miss when new official artwork is found; the former Vector and
Sloth misses were resolved this way. Never substitute another product's logo.

## Rules that keep the catalog honest

- **Look at every icon at 24px before naming it.** Marks that differ on a
  contact sheet can collapse to the same glyph at render size. Compare:
  ```bash
  T=$(mktemp -d)
  # ImageMagick 7 (Homebrew): prefix each command with `magick`.
  # ImageMagick 6 (Ubuntu apt): `convert` and `montage` are standalone commands.
  if command -v magick >/dev/null; then IM="magick"; MONTAGE="magick montage"; else IM="convert"; MONTAGE="montage"; fi
  $IM icons/<a>.png -resize 24x24 -background white -flatten -resize 400% "$T/a.png"
  $IM icons/<b>.png -resize 24x24 -background white -flatten -resize 400% "$T/b.png"
  $MONTAGE "$T/a.png" "$T/b.png" -tile 2x -geometry +8+8 "$T/cmp.png"
  ```
- **PNG, comma-joined.** `image=data:image/png,<base64>` — a comma, never
  `;base64,` (truncates the mxCell style and drops every property after it). An
  SVG data URI exports as an empty box under headless Draw.io.
- **Never invent or counterfeit a vendor logo.** No redrawn "close enough"
  mark and no generic icon passed off as a brand. When steps 1–4 miss, the box
  stays plain (step 5).
- **One box, one product.** A box with a logo holds only that product. A family
  that shares one catalogued logo may share a box: VictoriaMetrics, VictoriaLogs
  and VictoriaTraces all resolve to `victoriametrics` through the manifest
  aliases. A different product gets its own box, or the products go in a frame
  that carries no logo. The failure this prevents: a "VictoriaMetrics · … ·
  ClickHouse" box under the VictoriaMetrics logo told readers ClickHouse was part
  of VictoriaMetrics.
  - `validate.py` warns (`house.one_box_many_products`) when a logo box lists
    another catalogued product as one of its parts, meaning an item of a label
    line split on `·`, `+` or `,`.
  - A mention is not a part: "Pyroscope SDK" in a Go-process box, "Temporal
    workers", and table or bucket names like `otel_traces` are fine.
- **A namespace box takes a logo only when the namespace runs one product.**
  `identity` (Keycloak) and `envoy-gateway` do; `monitoring` (VMAgent and Grafana)
  and `product` (product-db and PgDog) do not. `icon_style.py audit` follows the
  same rules:
  - it never asks for a logo on a frame;
  - it ignores a box naming several products;
  - it ignores a product name inside a compound such as `logs/clickhouse`.
- **Icon the box's subject, not its prose.** A box titled *Leaf certificates*
  whose second line says "cert-manager-issued" gets no cert-manager logo.
- **A cylinder takes its engine's logo.** A datastore box gets the logo of the
  engine that stores the data (`postgresql` on a CNPG cluster), never of the
  operator around it or of a bucket. A cylinder that groups several stores
  ("Telemetry stores") stays plain, by the rule above. Database *names* in its
  label (`keycloak · temporal`) can trip `house.one_box_many_products`; that WARN
  is expected there, because they name databases, not products.
- **Never on a grouping frame.** A logo on a frame labels the grouping, not a
  thing, and floats over the border. `validate_house.py` errors on this.
- **Adding one:** rasterise to PNG at 64px, drop it in `assets/icons/`, then
  regenerate its `manifest.json` entry (file, bytes, sha256, label, source,
  license) and eyeball it at 24px. Record a genuine miss as `none` so the next
  pass does not repeat the search.
