# Open questions about the technical docs

The guides on [the docs site](https://knowledge-base.duyne.workers.dev/docs/) were checked against this repository on 2026-12-28 and 2026-12-29. These are the statements that check could not settle. Each one names the test that would settle it. Nothing was run on a live cluster. Add a new doubt here with the page, the statement and the test.

## Connect an AI client to the MCP servers

Page: [mcp-servers-connect.md](https://knowledge-base.duyne.workers.dev/docs/ai/mcp-servers-connect/).

| Statement on the page | Doubt |
|---|---|
| The client configurations for VS Code, Cursor and Claude Desktop (`mcp-remote`). | They follow the upstream documentation of 2026-12-29, but nobody has connected a client to these servers with them. Turn the MCP servers on in Kind, connect each client over `https://` with `homelab-ca` trusted, and list the tools. |
| Troubleshooting: `kubectl exec <mcp-pod> -- wget` tests the path from the VictoriaMetrics MCP pod. | The image may hold no `wget`. Run the command once on Kind. |

## MCP servers for AI-assisted observability and GitOps

Page: [mcp-servers.md](https://knowledge-base.duyne.workers.dev/docs/ai/mcp-servers/).

| Statement on the page | Doubt |
|---|---|
| Every other workload secret comes from OpenBAO through External Secrets, and the Grafana MCP serves 59 tools. | The design was last run on 2026-08-20. On the next Kind run with the servers on, count the tools and compare the operator-made Secrets with the list. |

## GKE internal DNS on GCP

Page: [gke-internal-dns.md](https://knowledge-base.duyne.workers.dev/docs/networking/gke-internal-dns/).

| Statement on the page | Doubt |
|---|---|
| Pods resolve a Cloud DNS private zone when the cluster DNS provider sends the query to the VPC resolver, and custom upstream servers can hide the zone. | The Google pages read on 2026-12-29 describe `stubDomains`, `upstreamNameservers` and `169.254.169.254`, but none states the default path from kube-dns to a private zone. To settle it: on a GKE Standard cluster, run `nslookup` for a private-zone name from a Pod, with and without `upstreamNameservers`. |

## Alert catalog

Page: [alerting/alert-catalog.md](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/alert-catalog/).

| Statement on the page | Doubt |
|---|---|
| Rows marked `VERIFY-AT-KIND`: `EdgeUpstreamNoHealthyEndpoints`, `EdgeUpstreamTimeoutRatioHigh`, `EdgeCertExpiringSoon`, the seven adopted ClickHouse alerts on the per-pod `:9363` scrape, the two KEDA job names and the `KubeHPAMaxedOut` series. | The rows match the rules in the repository, but nobody has seen the series on a cluster. On Kind, run each expression in VMSingle without its threshold. A series with the expected labels closes the row, and the marker can go from the page and from the rule file. |

## Kind E2E audit

Page: [kind-e2e-audit.md](kind-e2e-audit.md).

| Statement on the page | Doubt |
|---|---|
| K3.5: `edge-isolation-sweep.sh --live` is not trustworthy as of 2026-08-21. | Settled by running `./scripts/edge-isolation-sweep.sh --live` five times on a settled Kind cluster. If all five runs agree and `inventory:9090` reads `closed`, the warning can go. |
