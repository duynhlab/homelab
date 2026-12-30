# Kind E2E audit

The cluster gate: the runbook that proves Flux delivered what the manifests
promise, on a Kind cluster built from zero. Twin of
[`local-stack/docs/e2e-audit.md`](../../local-stack/docs/e2e-audit.md) — the
Compose gate — and deliberately **not** a repeat of it.

**Applies to:** The Kind cluster `homelab`, brought up from this repository

**Complements:** [Compose E2E release audit](../../local-stack/docs/e2e-audit.md). That gate proves the application contract; this one proves delivery, admission, the real edge, and cluster-only telemetry

**Execution:** By hand, in `bash`, on a cluster recreated from scratch. macOS + podman and Linux + Docker are both supported — see [K0](#k0-the-machine)

**Estimated:** 90–120 minutes, most of it waiting on reconciliation

**Evidence:** The block in [K6.1](#k6-evidence-and-teardown), pasted into the pull request or release record

**Pass decision:** `ELIGIBLE` only when every row that is not marked *optional* passes

**Failure decision:** `BLOCKED` — a Kind failure blocks the homelab pull request even when the Compose candidate passed

## What this audit is for

The Compose gate already proved the **application contract** — API rows, browser
rows, telemetry rows, and a Playwright suite, all against the same service code.
Repeating that here would cost hours and prove nothing new.

What only a cluster can prove is everything Compose has no equivalent for:

1. **Flux actually delivers** what the manifests promise, in dependency order.
2. **The images running are the images pinned** — Compose builds from a working
   copy and never touches a tag. It also never touches an image *platform*, which
   is how the fleet's amd64-only manifest lists survived every green Compose run
   ([2026-08-20](#2026-08-20-the-arm64-bring-up)).
3. **Admission, secrets and network policy** exist at all.
4. **The real edge** — TLS, Host-header routing, HTTP→HTTPS.
5. **Controller-minted credentials** — the Grafana MCP server consumes a token
   the Grafana Operator writes, which has no Compose analogue at all
   ([K3.6](#k3-admission-secrets-isolation)). 💤 Off since 2026-08-21; the row
   records its last verified pass.
6. **Kubernetes resource attributes** — `k8s.pod.name`, `k8s.namespace.name` and
   the `GrafanaDashboard` reconcile path only exist here.

### Why this file is permanent

Its ancestor was `KIND-E2E-CHECKLIST.md` at the repository root, whose own last
row said "delete this file and close its pull request". That model was the
problem: the Kind gate **recurs**, so every audit re-derived the checklist from
scratch, and the file rotted while it sat in an open pull request. Rows that
name a version number rot fastest, which is why the pin, hostname, dashboard and
Kustomization rows below are **commands that read the answer out of git**, not
tables of numbers. Findings live in [Kind audit history](#kind-audit-history) rather than
dying with the file.

### Where the gate sits

```mermaid
flowchart TD
  subgraph service["Service repos"]
    code["Candidate commits on dev<br/>service / pkg / frontend"]
    pin["Pin sha-&lt;short&gt; in<br/>kubernetes/apps/"]
  end
  subgraph compose["Compose gate — application contract"]
    ca["Phase A — API contract"]
    cb["Phase B — real browser"]
    cc["Phase C — telemetry"]
  end
  subgraph release["Release"]
    merge["Merge to main"]
    tag["Tag vX.Y.Z"]
  end
  subgraph kind["Kind gate — THIS runbook"]
    k0["K0 machine"] --> k1["K1 bring-up + seed<br/>+ activate worker version"]
    k1 --> k2["K2 delivery vs pins"]
    k2 --> k3["K3 admission / secrets / isolation"]
    k3 --> k4["K4 real edge + identity"]
    k4 --> k5["K5 the four signals"]
    k5 --> k6["K6 evidence + teardown"]
  end

  code --> ca --> cb --> cc --> pin --> k0
  k6 -->|"ELIGIBLE"| merge --> tag --> done["Release recorded"]
  k6 -->|"BLOCKED"| code

  classDef service fill:#cffafe,color:#164e63,stroke:#0891b2;
  classDef platform fill:#ede9fe,color:#4c1d95,stroke:#7c3aed;
  classDef edge fill:#dbeafe,color:#1e3a8a,stroke:#2563eb;
  classDef data fill:#dcfce7,color:#14532d,stroke:#16a34a;
  class code,pin service;
  class ca,cb,cc platform;
  class merge,tag,done data;
  class k0,k1,k2,k3,k4,k5,k6 edge;
```

**Legend** — cyan: candidate code. Purple: the Compose gate. Blue: this runbook's
groups. Green: release state. The Kind gate runs on the **pinned** `sha-<short>`
images, built from `dev`, before the promotion to `main` and the release tag. The
tag then adds a version to the same tested digest
([branching and release](https://knowledge-base.duyne.workers.dev/docs/ci-cd/branching-and-release/#cut-a-release)).

## Preconditions

1. **The tags this audit asserts are already pinned.** `kubernetes/apps/` must
   carry the `sha-<short>` tags of the candidate commits. Running the audit before
   the pins move audits the previous set and its evidence block is worthless.
2. **The Compose gate passed on the same code.** This runbook assumes the
   application contract is settled; a Compose failure is not something to
   discover here.
3. **Start from no cluster.** `make down` first if one exists. Cumulative
   telemetry and adopted-but-stale Flux objects both make a re-used cluster
   unable to tell "this candidate produced it" from "the last run left it".
4. **Run every shell block in `bash`.** The two zsh traps documented in the
   [Compose gate](../../local-stack/docs/e2e-audit.md) apply verbatim: `USERNAME`
   is a zsh special parameter, so `USERNAME=alice ./keycloak-token.sh` silently
   mints a token for the host account; and zsh does not word-split unquoted
   parameters, so multi-word command handles are passed as one argument.

---

## K0: The machine

- [ ] **K0.1** A container runtime answers, and `kind` will use it.
  `scripts/kind-up.sh` and `scripts/kind-down.sh` call `docker inspect|run|network
  connect|rm` **unconditionally** — they never probe for a provider — so a podman
  host needs the podman socket exported as `DOCKER_HOST`.

  On **macOS + podman** the full sequence, including two load-bearing kernel
  settings and the disk-headroom check, is
  [`setup.md` § Before you start](https://knowledge-base.duyne.workers.dev/docs/platform/setup/#before-you-start). Read it
  rather than transcribing it; the short version is:

  ```bash
  export DOCKER_HOST="unix://$(podman machine inspect --format '{{.ConnectionInfo.PodmanSocket.Path}}')"
  podman machine ssh 'sudo sysctl -w net.ipv4.ip_unprivileged_port_start=80'
  podman machine ssh 'sudo sysctl -w kernel.keys.maxkeys=20000 kernel.keys.maxbytes=4000000'
  podman machine ssh 'df -h /'   # a near-full VM fails as RBAC/EOF errors, not as "no space"
  docker info >/dev/null && echo ok
  ```

  Do **not** set `KIND_EXPERIMENTAL_PROVIDER=podman`: with the socket exported,
  kind's Docker provider drives podman's Docker-compatible API, and the
  2026-09-01 full rebuild ran clean without it.

  **Neither sysctl survives `podman machine stop`.** Re-apply them after every
  VM restart, before `make cluster-up`.
  **FAIL:** `docker info` errors; or the port sysctl is missing and creation dies
  at "Preparing nodes" with `rootlessport cannot expose privileged port 80`; or
  the keyring sysctl is missing and CNPG's `postgres` container crash-loops on
  **exit 128** with `unable to join session keyring: disk quota exceeded` — a
  container-runtime quota wearing a database costume.

- [ ] **K0.2** Bring-up tools present. `make prereqs` checks six:
  `flux kubectl kind helm docker tofu`, then `kind-floor` asserts the Kind CLI
  is at least `KIND_MIN_VERSION` (v0.33.0, which the pinned node image needs;
  `make cluster-up` runs the same check). `tofu` must be ≥1.11, or export
  `TF_BIN=terraform`. `git` needs an `origin` remote.
  `make prereqs`
  **FAIL:** any `MISS` or `FAIL` line.

- [ ] **K0.3** Validation tools present. **`make prereqs` does not check these**
  and `make validate` needs all of them:
  `for b in yq kustomize kubeconform curl kyverno; do command -v $b >/dev/null && echo "OK $b" || echo "MISS $b"; done`
  Minimums: `yq` ≥4.50, `kustomize` ≥5.8, `kubeconform` ≥0.7.
  **FAIL:** any `MISS`.

- [ ] **K0.4** Host ports 80, 443 and 5050 are free. 80/443 are the kind
  `extraPortMappings` (container 30080/30443); 5050 is the local registry.
  Linux: `ss -ltnp '( sport = :80 or sport = :443 or sport = :5050 )'`.
  macOS: `lsof -nP -iTCP -sTCP:LISTEN | grep -E ':(80|443|5050) '`.
  **FAIL:** anything listening. Rootless Docker cannot bind <1024 at all;
  rootless podman needs K0.1's port sysctl.

- [ ] **K0.5** Egress reaches Docker Hub, `ghcr.io`, `quay.io`, the OpenTofu
  registry, `raw.githubusercontent.com` and `grafana.com`. Every image pulls
  anonymously — there is no `imagePullSecret` anywhere in `kubernetes/`. The last
  two are not incidental: 16 of the 25 `GrafanaDashboard` CRs fetch their JSON by
  `url:` at reconcile time ([K5.7](#k5-the-four-signals)).
  **FAIL:** a proxy that intercepts TLS, or an airgap.

- [ ] **K0.6** Every hostname the edge serves resolves. Do not check a frozen
  list — read it out of the script, which is itself kept in step with
  `kubernetes/infra/configs/envoy-gateway/routes/`:
  ```bash
  sudo scripts/setup-hosts.sh
  getent hosts $(awk '/^HOSTS=\(/,/^\)/' scripts/setup-hosts.sh \
    | grep -oE '[a-z0-9.-]+\.duynh\.me') | awk '{print $2}' | sort -u | wc -l
  # compare with the routes the kustomization ENABLES (routes/mcp.yaml is
  # commented out, so a bare glob over routes/*.yaml over-counts by four):
  sed -n 's|^  - \(routes/.*\.yaml\)|kubernetes/infra/configs/envoy-gateway/\1|p' \
      kubernetes/infra/configs/envoy-gateway/kustomization.yaml \
    | xargs grep -hoE '^ *- [a-z0-9.-]+\.duynh\.me' | sed 's/^ *- //' | sort -u | wc -l
  ```
  `getent` does not exist on macOS — use `dscacheutil -q host -a name <host>` or
  a `for h in …; do ping -c1 -W1 $h; done` loop there.
  **Rule:** every hostname in a route's `hostnames:` list must appear in
  `setup-hosts.sh`, and `getent` must answer for all of them. A route hostname
  missing from the script is simply unreachable, with no error pointing at
  either file. The reverse (an entry in the script with no route) is harmless but
  worth noting.
  **FAIL:** a route hostname that does not resolve.

- [ ] **K0.7** Every pinned image carries a leg for **this host's architecture**.
  Compose builds from a working copy for the host's own architecture and never
  consults a published manifest list, so it is structurally unable to catch this;
  a cluster pulls the index. On arm64 the difference is a bring-up versus a fleet
  of `CrashLoopBackOff` / `exec format error` pods that read as application bugs.

  Ask the registry, before there is a cluster or even a container runtime — the
  GHCR manifest API answers anonymously, so no daemon and no `buildx` are needed:
  ```bash
  uname -m   # arm64 / aarch64 -> every pin below must list linux/arm64

  arch_legs() {  # $1 = ghcr.io/duynhlab/<repo>/<image>   $2 = tag
    local repo="${1#ghcr.io/}" tok
    tok=$(curl -s "https://ghcr.io/token?scope=repository:${repo}:pull&service=ghcr.io" | jq -r .token)
    curl -s -H "Authorization: Bearer $tok" \
      -H 'Accept: application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json' \
      "https://ghcr.io/v2/${repo}/manifests/$2" \
      | jq -r 'if .manifests then [.manifests[] | select(.platform.architecture != "unknown")
               | "\(.platform.os)/\(.platform.architecture)"] | sort | join(" ")
               else "SINGLE-PLATFORM (not an index)" end'
  }

  # Every service, straight from the pins (the chart renders <name>-service/<name>-service):
  for f in kubernetes/apps/services/*.yaml; do
    n=$(basename "$f" .yaml); t=$(yq '.spec.defaultValues.image_tag' "$f")
    printf '%-16s %-8s %s\n' "$n" "$t" "$(arch_legs ghcr.io/duynhlab/$n-service/$n-service "$t")"
  done
  # The three standalone workloads that carry their own repository + tag:
  for f in kubernetes/apps/frontend-rs.yaml kubernetes/apps/backoffice-rs.yaml \
           kubernetes/apps/mockpay.yaml; do
    grep -HE 'repository:|  tag:' "$f"
  done   # then run arch_legs on each pair
  # The two workers are NOT in that loop and must not be: each is a
  # WorkerDeployment whose image is one field, not a repository/tag pair. K0.8
  # reads them with yq.
  ```
  **Want:** `linux/amd64 linux/arm64` on every first-party pin.
  **FAIL:** `SINGLE-PLATFORM`, or a missing `linux/arm64` on an arm64 host — with
  **one expected exception**, below.

- [ ] **K0.8** **Every first-party image the cluster pins has an `arm64` leg —
  including the workers.** This row was an *expected finding* until 2026-08-21:
  `order-service:1.13.2` was amd64-only and could not be re-tagged, because
  re-tagging changes the code behind a determinism-frozen build id. The escape
  hatch was a new build id, which is cheap exactly when the replay corpus says
  the code is compatible — `gen3` was recorded from the P4 code 1.13.2 ran and
  replays green on 2.4.0, so the worker moved to `order-worker-2-4-0.yaml` and
  the gap closed. Assert it rather than assume it:
  ```bash
  # The service pins are the K0.7 loop. The worker tags are not in it: they live in
  # the two WorkerDeployments, so read them from there. arch_legs comes from K0.7.
  for f in kubernetes/apps/order-worker.yaml kubernetes/apps/checkout-worker.yaml; do
    IMG=$(yq 'select(.kind == "WorkerDeployment") | .spec.template.spec.containers[0].image' "$f")
    echo "$IMG $(arch_legs "${IMG%:*}" "${IMG##*:}")"   # want amd64 AND arm64
  done
  ```
  **FAIL:** any pinned first-party tag missing `linux/arm64`. On an arm64 node
  that is not a degraded pod — nothing starts at all, and for the order worker the
  order saga has no poller.
  **If it is a worker specifically**, a new build is the only correct move — but
  since [ADR-054](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-054-temporal-worker-controller/) that IS
  editing the pin: the controller derives a fresh build id from the changed pod
  template and rolls the new version in beside the old one. What used to be the
  silent-hang shape (an in-place tag bump stranding pinned workflows) is now the
  supported path, and the `WorkerDeployment` in `kubernetes/apps/` is the only file
  to touch.

---

## K1: Bring-up

- [ ] **K1.1** `make validate` passes on the checked-out revision, before any
  cluster exists. It needs no cluster.
  **FAIL:** any schema or kustomize error.

- [ ] **K1.2** `make up` completes. It is
  **`cluster-up` → `flux-push` → `flux-up`**, in that order, because the
  FluxInstance's sync source `oci://homelab-registry:5000/flux-cluster-sync` must
  exist before the OpenTofu bootstrap runs.
  > `kubernetes/clusters/local/README.md` documents the **opposite** order
  > (`flux-up` before `flux-push`). Do not follow it.
  **FAIL:** a non-zero exit; read `scripts/flux-up.sh`'s header before retrying.

- [ ] **K1.3** The cluster is the expected shape: 1 control-plane + 3 workers on
  the `node_image` pinned in `scripts/kind-up.sh` (every node's image ID equals its
  digest), and the registry container is up.
  `kubectl get nodes -o wide && docker ps --filter name=homelab-registry`
  **FAIL:** fewer than 4 nodes, or no registry.

- [ ] **K1.4** **Every** Flux Kustomization reports Ready. Count them rather than
  trusting a number in prose:
  ```bash
  DECLARED=0
  for f in $(sed -nE 's/^ +- ([a-z][a-z0-9-]*\.yaml).*/\1/p' kubernetes/clusters/local/kustomization.yaml); do
    DECLARED=$((DECLARED + $(grep -c '^kind: Kustomization$' "kubernetes/clusters/local/$f")))
  done
  echo "declared=$DECLARED  expected total=$((DECLARED + 1))   # + flux-system, generated by the FluxInstance"
  flux get kustomizations -A
  kubectl get kustomization -A -o json | jq -r '
    .items[] | select(.status.conditions[]? | select(.type=="Ready" and .status!="True"))
    | "\(.metadata.name): \(.status.conditions[] | select(.type=="Ready") | .message)"'
  ```
  On 2026-12-29 that is **31 applied + `flux-system` = 32**. First reconcile takes 5–10
  minutes; `temporal-local` is the long pole at a 20m timeout.
  **FAIL:** any name printed by the last command, or a Ready count below
  `DECLARED + 1`.
  > **Count from `kustomization.yaml`, not from the directory.** Grepping
  > `clusters/local/*.yaml` for `kind: Kustomization` over-counts, because a file
  > can sit on disk without being referenced. `mcp.yaml` has done that since
  > 2026-08-21, when its entry was commented out and the file kept.

- [ ] **K1.5** If and only if `envoy-gateway-config-local` is not Ready, check the
  NodePort collision first — it is the documented failure mode and it looks
  nothing like a traffic problem.
  `kubectl -n envoy-gateway get svc -l gateway.envoyproxy.io/owning-gateway-name=platform -o yaml | grep -A2 nodePort`
  **FAIL signature:** the API server refused to allocate 30080/30443 because
  something else holds them.

- [ ] **K1.6** **Seed demo data.** `scripts/kind-seed.sh` (homelab #836) — the
  cluster has no equivalent of local-stack's eight `command: ["seed"]` one-shot
  services, because seed data is not desired state and Flux would re-run it
  forever, which is why the script lives in `scripts/`, not `kubernetes/apps/`.
  ```bash
  scripts/kind-seed.sh          # all eight; or name a subset
  ```
  It derives **one Job per service from the running Deployment**, so each Job
  inherits the exact image of the service and the database connection of its
  `migrate` init container: the seed writes as the migrator, straight to the
  primary. A hand-written Job would seed the wrong database while looking correct. It makes exactly one deliberate override: `ENV`. The fleet runs with
  `ENV=production` (the ResourceSet sets it fleet-wide) and every seed refuses to
  run there; the Job sets `ENV=development`, and a `kubectl config
  current-context` guard (`kind-*` only) is what keeps that override off a real
  cluster. **Do not remove the guard.**
  Eight services seed: `user product cart order review shipping notification
  inventory`. `payment` and `checkout` have no seed.
  > **Seeding is a first-fill, not a refill — and the load row empties it.**
  > `make e2e-load` drove SKU 1 from 50 down to **0**, after which a load run
  > rejected **51 of 60** orders and the checkout/inventory/product SLOs burned
  > into `page`, which reads exactly like a broken platform. Re-running
  > `kind-seed.sh` does **nothing**: the inventory seed is
  > `INSERT ... ON CONFLICT (sku_id, warehouse_id) DO NOTHING`, so once the rows
  > exist it is a no-op. Top up with
  > ```bash
  > make e2e-restock GATE=kind    # reads balances, receives only the deficit
  > ```
  > It posts **receipts** rather than touching `inventory_balances`, because the
  > seed file itself says a real balance arrives one way only — an explicit
  > RECEIVE movement through the normal write path. Measured: 56 confirmed / 2
  > rejected afterwards, against 10 / 51 before, and the SLO pages cleared.
  > Re-running it is a no-op once every SKU is at baseline.
  >
  > **The ledger invariant is already broken, by the seed.** `on_hand ==
  > SUM(on_hand_delta)` holds for every SKU created through the API (29, 30, 33,
  > 34, …) and fails for all **13 seeded** ones, which carry an `on_hand` the raw
  > INSERT wrote and **zero** movements to account for it. Do not read a
  > non-zero count from that check as damage from a restock — restock is the only
  > thing that ever *adds* a movement for those SKUs.
  **FAIL:** a non-zero exit. Read the tailed Job logs it prints — a seed that
  fails on an empty database is a migration problem, not a seeding one.
  > **One thing in the worker logs looks like a defect on a fresh cluster and is
  > not. A reader flagged it during the 2026-08-21 run, which is the point of
  > writing it down.**
  >
  > **`order-worker` logs a burst of `42P01`.** The worker Deployment and the
  > order API's `migrate` init container have no ordering relationship, so the
  > worker starts first and its sweep loops query tables that do not exist yet:
  > ```
  > ERROR: relation "fulfillment_start_requests" does not exist (SQLSTATE 42P01)
  > ERROR: relation "cancellation_requests"      does not exist (SQLSTATE 42P01)
  > ERROR: relation "orders"                     does not exist (SQLSTATE 42P01)
  > caller=sweeploop/sweeploop.go:36  "fulfillment start dispatcher sweep failed"
  > ```
  > Measured on 2026-08-21: the worker pod was **100 seconds older** than the API
  > pod, errors ran for about **2.5 minutes**, and stopped by themselves the
  > moment `migrate` reported `ready=true exit=0` — **0 occurrences in the
  > following 60 seconds**. Confirm it healed rather than assuming it:
  > `kubectl -n order logs <worker> --since=60s | grep -c 42P01` must be `0`.
  > A count that stays non-zero after the API is Ready is a real failure.
  >
  > **`temporalx: worker versioning off` is a defect from either worker.** Both run
  > under the Worker Controller since
  > [ADR-064](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-064-all-workers-under-controller/), which
  > injects `TEMPORAL_DEPLOYMENT_NAME` and `TEMPORAL_WORKER_BUILD_ID` per version, so
  > each prints `worker versioning on` with a build id — see [K1.7](#k1-bring-up).

  **This row unblocks the rows the 2026-08-17 run could not run at all**:
  [K4.6](#k4-the-real-edge-and-identity), [K4.7](#k4-the-real-edge-and-identity),
  [K5.1](#k5-the-four-signals), [K5.3](#k5-the-four-signals) and
  [K5.7](#k5-the-four-signals) all need real rows in real tables.

- [ ] **K1.7** **Confirm the worker version needs no human.** This row used to be
  *"activate the worker deployment version"*: a fresh cluster was **born** in the
  `OrderSagaNotCompleting` state, because the Temporal database was new, the
  `order-fulfillment` deployment had no Current version, and the SDK is explicit
  that nil Current means *"all unversioned workers are the target"* — of which
  there were none. Every new order was accepted and dispatched nowhere. Fixing it
  meant running a Job by hand on **every** bring-up.
  [ADR-054](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-054-temporal-worker-controller/) removed that
  step: the Worker Controller registers the version and sets Current itself, so
  activation is desired state reconciled from git. This row now **proves the step
  is unnecessary** rather than performing it.
  Run **no** Job. Read what the controller did:
  ```bash
  kubectl -n order get wd order-fulfillment
  # want: CURRENT populated, TARGET equal to it, RAMP % empty (rollout settled)
  kubectl -n temporal exec deploy/temporal-admintools -- \
    temporal worker deployment describe --namespace mop \
      --address temporal-frontend.temporal.svc.cluster.local:7233 \
      --name order/order-fulfillment
  # NOTE the name: the controller composes <k8s-namespace>/<resource-name>,
  # so it is order/order-fulfillment, not the bare order-fulfillment ADR-030 used.
  kubectl -n order get po -L temporal.io/build-id
  # want: a Ready pod labelled with the CURRENT build id.
  # MORE than one build-id label is NORMAL, not a failure: a version stays up for
  # sunset.scaledownDelay (1h) after the server reports it drained, so a cluster
  # that has rolled once legitimately shows two. Check the extras are accounted for:
  kubectl -n order get wd order-fulfillment -o jsonpath='{range .status.deprecatedVersions[*]}{.buildID}{" drainedSince="}{.drainedSince}{"\n"}{end}'
  ```
  **FAIL:** `CURRENT` empty after the chain is Ready, or **no** pod carrying the
  Current build id, or a build-id label that appears on a pod while being absent
  from both `CURRENT` and `deprecatedVersions` (an orphan the controller is not
  tracking). Both reproduce the old failure mode, which still looks like
  nothing: orders stay `pending`, no error is logged, no activity fails, pods stay
  `Ready`, and the outbox gauges stay green because the workflow *did* start.
  Diagnosis is unchanged —
  [`OrderSagaNotCompleting`](https://knowledge-base.duyne.workers.dev/docs/runbooks/services/OrderSagaNotCompleting/).
  **If this row fails, suspect the controller, not the saga:** check
  `kubectl -n temporal get hr temporal-worker-controller-crds temporal-worker-controller`
  and the manager's logs before touching anything in `order`.

  > **Also asserted by `make e2e-saga GATE=kind`** (SG.4), which reads the same
  > facts over HTTP: the Temporal UI serves a JSON API carrying a deployment's
  > `routingConfig.currentDeploymentVersion.buildId` and a workflow's
  > `versioningInfo`. That comparison is **stronger** than reading the CRD's
  > status — the routing config is what the server actually dispatches on, while
  > the CRD reports what the controller believes it asked for. Keep the `kubectl`
  > form above for diagnosing a disagreement between the two.

- [ ] **K1.8** *(informational)* `make tf-plan` shows a zero diff.
  **FAIL:** a non-empty plan means the bootstrap did not converge.

---

## K2: GitOps delivered what the manifests promise

This is the largest gap in the repo today: **no command anywhere diffs the
running images against the committed pins.** That is this group's whole job.

The rule, not a table: **for every first-party workload, the running image tag
equals the tag committed for it in `kubernetes/apps/`.** Three workloads run the
image of another workload's service, and those couplings are the only thing that
cannot be derived from a single file — they get their own row (K2.3).

- [ ] **K2.1** Read the pins out of git.
  ```bash
  grep -H 'image_tag:' kubernetes/apps/services/*.yaml
  grep -Hn '  tag:' kubernetes/apps/frontend-rs.yaml kubernetes/apps/backoffice-rs.yaml \
                    kubernetes/apps/mockpay.yaml
  # Each worker's pin lives in its WorkerDeployment, as one image field:
  yq 'select(.kind == "WorkerDeployment") | .spec.template.spec.containers[0].image' \
     kubernetes/apps/order-worker.yaml kubernetes/apps/checkout-worker.yaml
  ```
  Eleven service pins (`kubernetes/apps/services/*.yaml`, one file per service) plus
  five standalone workloads: the `frontend-rs` (SPA) and `backoffice-rs`
  (`admin-service`) ResourceSets, the `mockpay` HelmRelease, and the
  `order-worker` and `checkout-worker` WorkerDeployments.

- [ ] **K2.2** Read the images actually running, and compare them to K2.1 line by
  line. Write the comparison into the evidence block as `<workload> <pinned> →
  <running> ✓`, one line per workload.
  ```bash
  kubectl get pods -A -o jsonpath='{range .items[*]}{.metadata.namespace}{"\t"}{.spec.containers[*].image}{"\n"}{end}' \
    | grep 'ghcr.io/duynhlab' | sort -u
  ```
  **FAIL:** any workload on a tag other than its pin. A pod stuck on the old tag
  usually means its HelmRelease did not upgrade — check
  `flux get hr -A | grep -v True` before blaming the pin.

- [ ] **K2.3** The coupled pins hold. Nothing in CI enforces these equalities, so
  assert them — the commands are verified against the current tree:
  ```bash
  W=kubernetes/apps; S=$W/services
  # checkout-worker is a WorkerDeployment: its tag is the one image field.
  [ "$(yq 'select(.kind == "WorkerDeployment") | .spec.template.spec.containers[0].image' $W/checkout-worker.yaml | cut -d: -f2)" = "$(yq '.spec.defaultValues.image_tag' $S/checkout.yaml)" ] \
    && echo "checkout-worker coupled" || echo "SKEW checkout-worker vs checkout"
  [ "$(yq 'select(.kind == "WorkerDeployment") | .spec.template.spec.containers[0].image' $W/order-worker.yaml | cut -d: -f2)" = "$(yq '.spec.defaultValues.image_tag' $S/order.yaml)" ] \
    && echo "order-worker coupled" || echo "SKEW order-worker vs order"
  [ "$(yq '.spec.values.image.tag' $W/mockpay.yaml)" = "$(yq '.spec.defaultValues.image_tag' $S/payment.yaml)" ] \
    && echo "mockpay coupled" || echo "SKEW mockpay vs payment"
  ```
  - **`checkout-worker` tracks `checkout`, and `order-worker` tracks `order`.** Same
    tag, moved together.
  - **`mockpay` tracks `payment`, by hand.** Its `tag:` carries the
    `$imagepolicy` marker for `flux-system:payment:tag`, but nothing enforces the
    equality, so it has skewed before — it sat at 1.5.3 while payment was 2.3.0
    through the 2026-08-17 run. **That skew is now closed** and both moved
    together through the multi-arch re-pin. Treat any future gap as a finding to
    file, not to fix in place.
  - **`order-worker` is re-tagged in place now, and that is the change.** Until
    2026-08-21 it could not be: `order-worker-2-4-0.yaml` pinned
    `order-service:2.4.0` and `scripts/flux-validate.sh`'s
    `validate_worker_build_id` enforced a four-way equality — env `BUILD_ID` ==
    `image.tag` == the build id in the filename == the cutover CronJob's
    `--build-id` — because a bump in place stranded that version's pinned workflows
    with no pollers, and it failed **silently**: no error, no failed activity, just
    orders that never left pending.
    Since [ADR-054](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-054-temporal-worker-controller/) the
    controller derives the build id from the pod template, so editing the tag in
    `kubernetes/apps/order-worker.yaml` mints a NEW version beside the old one
    rather than replacing it — the stranding shape is gone by construction. There
    is no filename, no CronJob and no env copy left to disagree, so the four-way
    check is retired; `validate_worker_versioning` now asserts what remains
    reachable (no leftover per-build manifests, a resolvable `connectionRef`, no
    hand-set version identity, no `spec.replicas`), for both workers.
    `make validate` runs it; assert here that it still passes:
    `./scripts/flux-validate.sh 2>&1 | tail -1   # want "INFO - All validations passed"`
  **FAIL:** a skew other than a deliberate, recorded one.

- [ ] **K2.4** `auth` is absent, and git pins **11** services. auth-service was
  retired in RFC-0024 P5 and Keycloak replaced it; its cluster surface, database
  triplet and pg_hba rule were all deleted.
  ```bash
  ls kubernetes/apps/services/*.yaml | wc -l      # want 11
  kubectl get ns | grep -c '^auth '               # want 0
  ```
  **FAIL:** an `auth` namespace, Deployment, or database exists.

- [ ] **K2.5** All eight ResourceSets that `apps-local` health-checks are Ready:
  `rs-identity`, `rs-catalog`, `rs-checkout`, `rs-fulfillment`, `rs-comms`,
  `rs-frontend`, `rs-backoffice`, `rs-analytics`.
  `kubectl get resourcesets -A`
  **FAIL:** any not Ready —
  [`application-delivery.md`](https://knowledge-base.duyne.workers.dev/docs/platform/application-delivery/) has the recurring template
  errors and how to read them.

- [ ] **K2.6** Every HelmRelease is Ready.
  `flux get helmreleases -A | grep -v True || echo "all Ready"`

- [ ] **K2.7** *(build-arg contract — cannot be checked with kubectl)* The pinned
  `frontend` and `admin-service` tags were **built** with the cluster's Keycloak
  URL/realm/client baked in. A tag built for Compose loads fine and then talks to
  `localhost` from the operator's browser. Confirm against the CI run that
  produced each tag.
  **FAIL:** K4.6/K4.7 will fail later and the cause will look like a Keycloak
  problem.

---

## K3: Admission, secrets, isolation

- [ ] **K3.1** Kyverno: the violation set matches the **registered exceptions**.
  Note the assertion carefully — only `disallow-default-namespace` denies
  (`validationActions: [Deny]`); every other active policy is `Audit`, so "no violations" is the wrong thing to
  expect and "it admitted everything" proves little.
  ```bash
  kubectl get clusterpolicyreport -A
  kubectl get policyreport -A -o json | jq -r '
    .items[].results[]? | select(.result=="fail") | "\(.policy)/\(.rule): \(.resources[0].namespace)/\(.resources[0].name)"' | sort | uniq -c
  # the registered set, from git:
  ls kubernetes/infra/configs/kyverno/exceptions/*.yaml | grep -v kustomization
  ```
  There are **no** exceptions since 2026-09-30. `openbao` and
  `postgres-operators` were removed as inert in ADR-078 step 3, when every pod
  passed the ten CEL baseline checks without them. `vector-hostpath` was deleted
  as inert on 2026-08-19. Policy results are now named per check
  (`disallow-capabilities`, …) rather than `pss-baseline`.
  Also note `pss-restricted-apps` is **disabled since 2026-08-17**; the Kind audit
  that disabled it is [recorded below](#2026-08-17-the-first-run).
  **FAIL:** any failing resource (no exception is registered).
  Catalog: [`docs/security/policy-exceptions.md`](https://knowledge-base.duyne.workers.dev/docs/security/policy-exceptions/).

- [ ] **K3.2** No registered exception has expired. None is registered today, so
  this command prints no date.
  `grep -rh 'expires-at' kubernetes/infra/configs/kyverno/exceptions/`
  **FAIL:** a date in the past — the exception is live but unowned.

- [ ] **K3.3** OpenBAO self-unsealed and ESO is serving. No manual unseal step
  exists; the bootstrap Job initialises, unseals, seeds, then **revokes root**.
  ```bash
  kubectl -n openbao get pods
  kubectl get clustersecretstore openbao -o jsonpath='{.status.conditions[*].status}{"\n"}'
  kubectl get externalsecrets -A | grep -v SecretSynced || echo "all synced"
  ```
  **FAIL:** a sealed pod, or an ExternalSecret not synced.
  > Do **not** try to fix a missing secret by re-running the Job — it revoked its
  > own root token and a re-run seeds nothing while exiting 0. Use the
  > procedure in [the OpenBAO runbooks](https://knowledge-base.duyne.workers.dev/docs/security/openbao-deployment/#operational-runbooks).

- [ ] **K3.4** Database isolation holds. `scripts/db-isolation-sweep.sh` is the
  role×database `pg_hba` matrix ADR-015 promised would run "at each bring-up", and
  no document other than this one schedules it.
  `./scripts/db-isolation-sweep.sh`
  Expect **252 rows, all PASS**: 147 on product-db (21 roles x 7 databases) and
  105 on platform-db (15 roles x 7 databases), of which 20 + 16 are `allow`
  (counts from the script's matrix, 2026-12-17). Every service has three roles
  (RFC-0029): `<svc>_runtime` and `<svc>_migrator` are allowed into the service's
  own database only, and `<svc>_owner` is rejected everywhere because it has no
  `pg_hba` line; `db_authz` (ADR-088) is allowed into `postgres` and every service
  database. The row count is itself an assertion: the script fails if it
  parses fewer verdicts than the matrix has pairs, so "PASS" cannot mean "probed
  nothing". Run it with no cluster reachable and it says `FAIL … parsed 0
  verdicts, expected 147`, not `PASS`. Two defects that used to sit on this row were fixed on
  2026-08-21 and should not be re-diagnosed: the arrays carried a retired
  **`auth`** role and database expecting an `allow` that pg_hba no longer has, and
  the script needed **bash 4** for `declare -A` while this machine ships bash 3.2
  — it died before probing anything, with `declare: -A: invalid option`.
  One gap is still open, and it is coverage rather than a failure: the pg_hba
  carries a **`keycloak`** role the matrix does not test. Keycloak connects direct
  to `:5432` because its Agroal pool needs long-lived connections and server-side
  prepared statements (ADR-041). Adding it means deciding its whole allow/reject
  row against every other platform role, so it is its own change — the script
  records the gap in a comment rather than pretending the matrix is complete.
  **FAIL:** any non-zero exit. A `missing` verdict means the script and the
  manifests disagree about which roles exist — fix whichever is wrong in its own
  PR, and do not relax the matrix to make the sweep green.

- [ ] **K3.5** Edge isolation holds — **and read what this row can and cannot
  prove.** `./scripts/edge-isolation-sweep.sh --live`
  **kindnet DOES enforce NetworkPolicy on this cluster — measured, not assumed.**
  On Kind 1.35.8 (2026-09-29, RFC-0032) a denied and an allowed probe per port gave
  `user`→`inventory:9090` and `user`→`inventory:8080` **closed** (4/4 and 3/3),
  while `order`→`inventory:9090` and `envoy-gateway`→`inventory:8080` were
  **open**. Probe it yourself with a plain pod rather than the sweep's `--live`
  mode (unreliable, below):
  ```bash
  IP=$(kubectl -n inventory get svc inventory -o jsonpath='{.spec.clusterIP}')
  kubectl run np-probe -n user --rm -i --restart=Never --image=busybox:1.37 \
    -- sh -c "nc -z -w 3 $IP 8080 && echo OPEN || echo CLOSED"   # want CLOSED
  ```
  > This row used to say the opposite. On 2026-08-21 a pod in `user` reached
  > `inventory:8080` and the row concluded that kindnet ships no NetworkPolicy
  > controller. That measurement is superseded: the same probe is closed on 1.35.8,
  > and [`network-policies.md`](https://knowledge-base.duyne.workers.dev/docs/networking/network-policies/) had recorded
  > enforcement on 1.34.3. Treat enforcement as something each run re-measures.
  Manifest mode below is still the isolation evidence the sweep gives; the probe
  above is what proves the policies are applied.
  **FAIL:** a non-zero exit — i.e. a manifest-mode gap (a namespace the edge must
  reach with no allow on that port, the blackhole risk) or an allow probe that
  cannot connect. A deny probe that answers `open` prints `SKIP`, not FAIL: the
  script still assumes that kindnet enforces nothing. Use the probe above instead.
  The stale-`auth` warning that used to sit on this row is **resolved**:
  `EDGE_ALLOWS` now reads `cart checkout inventory notification order payment
  product review shipping user` on `:8080` plus `identity:8080` (Keycloak, for
  `id.duynh.me` + JWKS), with `EDGE_DENIES="inventory:9090"`. No `auth` entry
  remains. `analytics:8080` is missing from the list although the edge routes to
  it, so K4.13 is the row that proves that path. The script runs manifest-grep mode always and probes the cluster with
  `--live`.
  **FAIL:** non-zero exit.

  > **⚠️ `--live` mode is NOT TRUSTWORTHY as of 2026-08-21 — do not read a green
  > from it.** Measured on a settled cluster (all pods 17–19 minutes old, 0
  > restarts, every Service carrying endpoints), two runs a minute apart produced
  > **inverted** failing sets:
  > ```
  > run 1: cart, order, review  -> closed        (8 others open)
  > run 2: those three OPEN; checkout, inventory, notification, payment,
  >        product, shipping, user, identity -> closed
  > ```
  > The original probe was `nc -z -w 3 <ns>.<ns>.svc.cluster.local <port>`, run
  > sequentially for ~13 probes, each paying its own DNS lookup — so it conflated
  > "slower than 3s" with "port closed". Resolving the name once, retrying three
  > times with a 5s budget, and reporting `unresolved` separately (shipped the
  > same day) **reduced but did not remove** the nondeterminism: a following pair
  > of runs gave 12/12 PASS, then 2 spurious failures.
  > **And it cuts both ways, which is the dangerous half.** A probe that times out
  > for another reason also reports `closed`, which scores a **PASS** on a deny
  > expectation and looks like evidence of isolation.
  > Until this is fixed: treat `--live` as **informational only**. Manifest mode
  > (above) and the hand-run probe are the isolation evidence.

- [ ] **K3.6** **The four MCP servers — 💤 not deployed since 2026-08-21.** The
  owner turned them off: they were unused and the biggest idle consumers on the
  Kind host (`victoria-metrics-mcp` alone held 662Mi). `mcp.yaml` is commented out
  in [`clusters/local/kustomization.yaml`](../../kubernetes/clusters/local/kustomization.yaml),
  along with the `GrafanaServiceAccount` that minted their Grafana token and the
  `routes/mcp.yaml` HTTPRoutes. Re-enable by uncommenting those three lines and
  adding the four MCP hosts to `scripts/setup-hosts.sh`.
  **Run this row only after re-enabling.** It asserted the four HelmReleases plus
  the platform's first controller-minted credential: the Grafana Operator
  reconciles `GrafanaServiceAccount` (role `Viewer`) and writes a `glsa_…` token
  into `Secret/grafana-mcp-token`, in its own namespace only — which is why both
  the CR and the HelmRelease lived in `monitoring`.
  ```bash
  flux get hr -n monitoring victoria-metrics-mcp victoria-logs-mcp grafana-mcp
  flux get hr -n flux-system flux-operator-mcp
  kubectl -n monitoring get grafanaserviceaccount grafana-mcp
  kubectl -n monitoring get secret grafana-mcp-token \
    -o jsonpath='{.data.token}' | base64 -d | cut -c1-5   # want "glsa_"
  ```
  **FAIL:** a HelmRelease not Ready, or a missing/empty `grafana-mcp-token`. A
  missing token is a *controller* failure, not a secrets-store failure — ESO and
  OpenBAO are not in this path at all, so K3.3 passing tells you nothing about
  it. Note `expires` is deliberately unset: an expiring token is deleted and
  recreated by the operator, while the consumer reads it through env
  `secretKeyRef`, which does not hot-reload.
  > **Verified PASS on 2026-08-21, immediately before being switched off** — the
  > row was run first precisely so turning MCP off would not erase the evidence:
  > all four HelmReleases Ready (`grafana-mcp` 0.20.0, `victoria-logs-mcp` 0.1.0,
  > `victoria-metrics-mcp` 0.3.0, `flux-operator-mcp` 0.58.1),
  > `GrafanaServiceAccount/grafana-mcp` present, and the token's first five
  > characters were `glsa_`.
  Reachability through the edge is [K4.9](#k4-the-real-edge-and-identity), also
  not runnable while this is off.
  Reference: [`mcp-servers.md`](https://knowledge-base.duyne.workers.dev/docs/ai/mcp-servers/).

- [ ] **K3.7** Guarded database authorization has not drifted
  ([ADR-086](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-086-guard-membership-options/),
  [ADR-088](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-088-platform-owns-database-authorization/)).
  Three custom queries watch what CNPG cannot declare: `pg_role_membership`
  (PG18 `ADMIN` / `INHERIT` / `SET` of guarded edges), `pg_role_config` (each
  migrator's `role=<owner>`) and `pg_default_privileges` (each converted
  database's owner defaults). Asserted by `make e2e-smoke` (`smoke.js`): every
  guarded edge, role and database reports, and every drift series is `0`. The
  guarded edges are `vault_rotator → notification_runtime`, each
  `<svc>_migrator → <svc>_owner` (all ten services, on both clusters) and
  `db_authz → authz_admin`; a new service adds its rows to the queries and to
  `smoke.js` (`CONVERTED_SERVICES`) in the same PR.
  **FAIL:** a missing series (the query or exporter is broken, see
  [`CNPGRoleMembershipGuardMissing`](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGRoleMembershipGuardMissing/),
  [`CNPGAuthorizationGuardMissing`](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGAuthorizationGuardMissing/))
  or a drift of `1` (repair with the matching runbook; do not relax the row).

- [ ] **K3.8** The runtime login cannot change its schema (RFC-0029). As
  `<svc>_runtime`, through `pg_hba`: it reads its table, and `CREATE TABLE`,
  `ALTER TABLE`, `DROP TABLE` and `SET ROLE <svc>_owner` are each refused with
  a privilege error. `schema_migrations` is refused for a Job-owned database
  (`review`) and readable for a pgroles-owned one (the other nine; ADR-088
  PGR-10). `./scripts/db-authz-check.sh` (ten services, 120 checks).
  **FAIL:** any `K3.8-*` check not `PASS`, or fewer checks parsed than expected.

- [ ] **K3.9** The migrator is the owner from login (RFC-0029, ADR-088). As
  `<svc>_migrator`, with no `SET ROLE` anywhere: `current_user` is
  `<svc>_owner` at login and after `RESET ROLE`; its `rolconfig` is
  `role=<svc>_owner`; `CREATE TABLE` succeeds (rolled back); no relation in
  `public` is owned by anyone but `<svc>_owner` (extension members such as
  `pg_stat_statements`, created by CNPG as `postgres`, excepted); the membership
  reads `f/f/t`. Same script as K3.8.
  **FAIL:** any `K3.9-*` check not `PASS`. An object owned by the migrator means
  `role=` was missing when the migration ran: see
  [`CNPGRoleConfigDrift`](https://knowledge-base.duyne.workers.dev/docs/runbooks/postgresql/CNPGRoleConfigDrift/).

- [ ] **K3.10** The role catalog converged (ADR-088).
  `kubectl -n platform get job platform-db-authz` and `kubectl -n product get
  job product-db-authz` read `Complete`, and the most recent Job each CronJob
  created succeeded (`kubectl -n <ns> get jobs -l
  app.kubernetes.io/name=<cluster>-authz`); each log ends with
  `authz applied: roles [...] grants [...]`.
  **FAIL:** a failed run. The log names the service and the statement; a
  `permission denied to revoke privileges granted by role "postgres"` is drift
  only an operator can remove (see
  [`authorization.md`](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/authorization/#the-role-catalog-job)).

- [ ] **K3.11** The pgroles policies converged (ADR-088).
  `kubectl get postgrespolicies -A` lists one policy per pgroles-owned
  database (`platform-db-user`, `-shipping`, `-notification`; `product-db-`
  for all six product-db databases), each `Ready=True`, and
  `kubectl get postgrespolicyplans -A` holds no plan awaiting approval or
  failed.
  **FAIL:** a policy not Ready (read `.status.conditions` and the operator log
  in `pgroles-system`) or a plan that keeps re-planning the same SQL.

---

- [ ] **K3.12** The analytics reader sees the serving views and nothing else
  (RFC-0030 / ADR-069). `analytics_reader` is the only identity
  analytics-service accepts; the CHI grants it SELECT on the ten reviewed
  `analytics.*_live` views by name under a `readonly=2` profile. The sweep
  proves the ten positives and the negatives that matter: every raw table,
  `otel.*`, `pg_stat_ch.*`, `system.query_log`, INSERT, CREATE, DROP, another
  user's grants.
  ```bash
  # the serving layer is real CDC: cdc-local's peerdb-bootstrap + analytics-views Jobs Complete
  scripts/analytics-reader-sweep.sh
  ```
  **FAIL:** any `FAIL` line. A raw table that reads means the grant list
  widened; a view that refuses means the `analytics-views` Job did not create
  it (read its log, then K3.13).

- [ ] **K3.13** The CDC path came up with no manual step (RFC-0030, ADR-066).
  ```bash
  kubectl -n flux-system get kustomization cdc-local          # Ready
  kubectl -n peerdb get helmrelease peerdb                    # Ready
  kubectl -n peerdb get job peerdb-bootstrap                  # Complete
  kubectl -n monitoring get job analytics-views               # Complete
  kubectl -n product get publications.postgresql.cnpg.io      # 3, applied=true
  scripts/analytics/cdc-source-check.sh                       # G3.1–G3.4 PASS
  scripts/analytics/cdc-target-check.sh                       # G6.2 PASS
  ```
  On a cold bring-up `peerdb-bootstrap` waits up to one bootstrap CronJob period
  (10 min) after the publications apply, for the SELECT grants.
  **FAIL:** any line not as commented; a mirror not `STATUS_RUNNING` or a slot
  not `active`.

- [ ] **K3.14** The CDC slots survive a promotion (ADR-066, #1376). On the
  primary every `peerflow_slot_*` has `failover = t`; on each standby the same
  three exist with `synced = t`:
  ```bash
  kubectl -n product exec <pod> -c postgres -- psql -Atc \
    "SELECT slot_name, failover, synced FROM pg_replication_slots WHERE slot_type='logical'"
  ```
  **FAIL:** a slot with `failover = f`, or a standby missing a synced copy. A
  standby holding a NON-synced copy is the post-switchover state of #1377: run
  the guarded drop in the [CDC hub](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/cdc/operations/#check-the-old-primary-after-a-switchover).

## K4: The real edge and identity

> **Run these rows with one command.** `make e2e-smoke GATE=kind` asserts
> **K4.1–K4.5, K4.5s and K4.8** and prints a PASS/FAIL table per row — paste that
> table as the evidence for them ([ADR-056](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-056-k6-e2e-assertion-layer/),
> [`docs/reliability/k6.md`](https://knowledge-base.duyne.workers.dev/docs/ci-cd/k6/)). The `curl` in each row below stays as
> the **diagnostic** for a row the suite reports as failing: it shows the single
> request in isolation, which is what you want in your hand when you are working
> out why. What it is no longer is the gate — a status code read by eye cannot
> fail a release, and one of these rows had been unpassable for weeks without
> anyone noticing (see K4.3).

Compose reached everything on a fixed localhost port. The cluster reaches nothing
that way. Translation table:

| Compose | Cluster |
|---|---|
| edge `:8080` | `https://gateway.duynh.me` |
| Keycloak `:8081` | `https://id.duynh.me` |
| storefront `:3001` | `https://local.duynh.me` |
| portal `:3009` | `https://backoffice.duynh.me` |
| Grafana `:3002` | `https://grafana.duynh.me` |
| VictoriaMetrics `:8428` | `https://vmui.duynh.me` |
| VictoriaLogs `:9428` | `https://logs.duynh.me` |
| VictoriaTraces `:10428` | `https://victoriatraces.duynh.me` |
| Pyroscope `:4040` | `https://pyroscope.duynh.me` |
| vmalert `:8880` | `https://vmalert.duynh.me` — **service port is 8080** |
| Temporal UI | `https://temporal.duynh.me` |
| — | ~~`https://vm-mcp.duynh.me`, `vl-mcp`, `flux-mcp`, `grafana-mcp`~~ — 💤 MCP off since 2026-08-21, routes commented out ([K4.9](#k4-the-real-edge-and-identity)) |
| — | `karma`, `kyverno`, `slo`, `source`, `ui`, `openbao` (platform UIs). `jaeger` and `tempo` were removed with their backends ([RFC-0027](https://knowledge-base.duyne.workers.dev/docs/decisions/rfc/RFC-0027/)) |
| vmagent `:8429` | **no route** → `kubectl port-forward -n monitoring svc/vmagent-victoria-metrics 8429:8429` |
| ClickHouse `:8123` | **no route, by design** → `kubectl port-forward -n monitoring svc/clickhouse-clickhouse 8123:8123` |

The authoritative list is `kubernetes/infra/configs/envoy-gateway/routes/*.yaml`
(K0.6 reads it). Three cluster-only facts, each its own row because each silently
breaks a command copied from the Compose audit:

- [ ] **K4.1** Plain HTTP is redirected, not served. Asserted as **K4.1** by
  `make e2e-smoke GATE=kind`.
  **Want 301.** A body here means the redirect route is missing.

- [ ] **K4.2** TLS is the self-signed `homelab-ca`, so **every** `curl` needs `-k`
  (or `--cacert`). Kind has no Cloudflare token, so `platform-edge-tls` is patched
  to the local issuer. Asserted as **K4.2**.
  **FAIL:** a certificate error even trusting the CA, or an empty body. After K1.6
  this should return seeded products, not `[]`.

- [ ] **K4.3** Routing is by **Host header**, not by whatever answers the socket.
  Asserted as **K4.3** — a valid SNI carrying a Host no HTTPRoute claims.
  **Want 404** — the request was routed, and the routing layer found no route for
  that Host. A 200 would mean a route is bound too widely.
  > **This row could not pass as written until 2026-08-22.** It drove
  > `https://127.0.0.1/product/v1/public/products` and wanted 404. That request
  > never reaches HTTP: SNI may not carry an IP literal, so no TLS filter chain
  > matches and Envoy drops the connection — `curl` reports exit **35** and
  > `http_code` **000**, and k6 an EOF. The intent was right and the mechanism
  > was not; reaching the real listener with a valid SNI and an unclaimed Host
  > tests the same thing and can actually pass. Found by porting the row to k6,
  > which is the argument for porting rows.

- [ ] **K4.4** Both realms exist and are the ones from git
  (`kubernetes/infra/controllers/keycloak/configmap-realm.yaml`). Asserted as
  **K4.4** — each realm answers 200 and names itself.
  **FAIL:** a 404 → the ConfigMap did not mount, or the realm import did not run.
  The import is one-shot; a failed import needs a rebuild, not a retry.

- [ ] **K4.5** A customer token mints through the realm. There is **no password
  grant** — Direct Access Grants are disabled on both realms' SPA clients, so the
  helper does the Authorization-Code + PKCE dance with a cookie jar.
  **The cluster serves Keycloak over HTTPS with the self-signed `homelab-ca`, and
  `curl` will not verify it out of the box.** Without `KC_CACERT` or
  `KC_INSECURE` the very first request fails and the whole flow dies before a code
  is ever issued — and the failure used to read as a passing test. Both knobs are
  in `local-stack/scripts/keycloak-token.sh`; every invocation below sets one.
  ```bash
  KCT="local-stack/scripts/keycloak-token.sh"
  KC_URL=https://id.duynh.me KC_INSECURE=1 USERNAME=alice PASSWORD=password123 $KCT
  # Preferred — verify against the CA instead of skipping verification. Take the
  # CA from the cluster, NOT from git:
  #   CA=/tmp/homelab-ca.crt
  #   kubectl -n cert-manager get secret homelab-ca-secret \
  #     -o jsonpath='{.data.tls\.crt}' | base64 -d > $CA
  #   KC_URL=https://id.duynh.me KC_CACERT=$CA USERNAME=alice PASSWORD=password123 $KCT
  # (the live copy is Secret/homelab-ca-secret in cert-manager, distributed to
  #  labelled namespaces as ConfigMap/homelab-ca-bundle by trust-manager)
  ```
  > **The committed CA cannot validate a fresh cluster, and the runbook used to
  > say the opposite** ("the root is committed on purpose, so this needs no
  > cluster access"). cert-manager mints a **new self-signed CA on every
  > bring-up**: on 2026-08-21 the copy in
  > `configs/cert-manager/ca-source/homelab-ca.crt` carried serial
  > `6AF504AB…` dated 2026-05-05, while the cluster served `57B2C1F3…` issued
  > 05:04 that morning — `make up` time. Both paths were tried: the committed
  > file fails with `SSL certificate problem: unable to get local issuer
  > certificate` before a code is ever issued; the live Secret returns a token.
  > Only `KC_INSECURE=1` or the live CA works, and the live CA needs cluster
  > access — so the "no cluster access" claim was the wrong half to keep.

  `KC_URL` must be the origin the token's `iss` should carry — Keycloak derives
  `iss` from the request host and the edge SecurityPolicy pins the issuer exactly.
  `KC_REDIRECT` defaults to `http://localhost:3001/` for local-stack; if the
  cluster realm's `customer-spa` does not list that URI, pass the cluster's
  (`KC_REDIRECT=https://local.duynh.me/`) or the code exchange is refused.
  **FAIL:** empty output. Check `id.duynh.me` resolves (K0.6) before anything
  else, then that a TLS knob is set.

- [ ] **K4.5s A staff token mints through the workforce realm.** The audit had no
  staff mint anywhere — K4.7 exercised staff identity in a browser only — so
  nothing here could reach a `/protected/` route, and the surface went unverified
  on every cluster run. Asserted as **K4.5s** — different realm, different
  client, different redirect from K4.5, all three handled by the suite.
  **Want 200** with real rows. The hand-driven form is in
  [Diagnostics](#diagnostics), and it must run under `bash`, not zsh: zsh sets
  `USERNAME` itself to the OS user, so the assignment is ignored and the script
  logs in as whoever is at the keyboard. The suite mints in-process and does not
  have that problem.
  **FAIL:** `503 Authentication temporarily unavailable` means the service's
  staff JWKS is unreachable, not that identity is down — see
  [service communication](https://knowledge-base.duyne.workers.dev/docs/services/communication/). That was the state of all six
  `/protected/` services until 2026-08-22: the staff JWKS URL was left implicit,
  so each derived it from the public issuer and hairpinned to `127.0.0.1`.

- [ ] **K4.6** **The storefront signs in end to end** at `https://local.duynh.me`
  as `alice` / `password123`, in a browser, and the catalog shows **seeded
  products** — not an empty grid. Run it with the **agent-browser** skill (read it
  from the agent IDE, then `agent-browser skills get core`), the same tool the
  Compose gate's Phase B uses.

  **Trust `homelab-ca` in the SYSTEM keychain first, or this row cannot run.**
  The edge serves a `homelab-ca`-signed certificate and Chrome refuses it with
  `net::ERR_CERT_AUTHORITY_INVALID`. Measured 2026-08-25, in this order — the
  first three do **not** work and are recorded so nobody repeats them:
  `--ignore-certificate-errors` (modern Chrome ignores it),
  `--ignore-certificate-errors-spki-list=<leaf or CA SPKI>`, and a dedicated
  `--profile`. Adding the CA to the **login** keychain makes `curl` trust it
  while Chrome still refuses — Chrome reads root trust from the System keychain
  only. The step that works:
  ```bash
  kubectl get secret -n cert-manager homelab-ca-secret \
    -o jsonpath='{.data.tls\.crt}' | base64 -d > /tmp/homelab-ca.crt
  sudo security add-trusted-cert -d -r trustRoot \
    -k /Library/Keychains/System.keychain /tmp/homelab-ca.crt   # prompts for a password
  ```
  Remove it at teardown, next to [K6.3](#k6-evidence-and-teardown):
  ```bash
  sudo security delete-certificate -c homelab-ca -t /Library/Keychains/System.keychain
  ```
  Linux/NSS hosts use `certutil -d sql:$HOME/.pki/nssdb -A -t "C,," -n homelab-ca
  -i /tmp/homelab-ca.crt` instead. Delete the previous cluster's CA first with
  `certutil -d sql:$HOME/.pki/nssdb -D -n homelab-ca || true`, repeated until it
  fails when several entries exist: every fresh cluster mints a
  new `homelab-ca`, and an old entry under the same nickname leaves the browser
  rejecting the new chain (seen 2026-12-17).
  This is not a re-run of Compose Phase B. Compose proved the SPA works against
  services on localhost; what only the cluster can prove is the SPA talking to the
  **real edge** over **self-signed TLS** with an `iss` derived from
  `id.duynh.me` — the exact combination K2.7's build args decide.
  **FAIL:** `invalid_redirect_uri` → the realm's `redirectUris` do not list the
  cluster origin, and the realm import cannot be fixed in place. Rebuild.
  An empty catalog after K1.6 passed is a routing or CORS problem, not a seeding
  one.
  > The storefront's route layout moves between frontend majors. Read the pinned
  > tag's release notes rather than assuming `/` or `/products` is the grid.

- [ ] **K4.7** **The Backoffice portal signs in** at
  `https://backoffice.duynh.me` as the staff operator (`duyne`), lands on the
  shell, and its dashboard cards show **numerals from seeded data** rather than
  zeros or skeletons. Staff identity is the **`duynhlab-staff`** realm (ADR-050),
  a different realm from K4.5's.
  **FAIL:** landing on `/forbidden` is a role problem (the token lacks
  `backoffice_admin`), not a sign-in problem — read which one before reporting.
  Cards stuck at zero after K1.6 passed means the portal is reaching the edge but
  the aggregate routes are not wired.
  **Then reload the page while still signed in.** It must render the shell again
  with `Signed in as duyne`, and the network must show a
  `POST …/duynhlab-staff/protocol/openid-connect/token`. A blank page with no
  error is keycloak-js `check-sso` hanging: its `/silent-check-sso.html` iframe
  was refused. The edge must send `X-Frame-Options: SAMEORIGIN` (with
  `frame-ancestors 'self'`) for this host, not the `DENY` every other host gets:
  `curl -skI https://backoffice.duynh.me/silent-check-sso.html`. A first load
  with no session never uses that iframe, so it passes either way. Only the
  reload catches this, which is why the row names it.

- [ ] **K4.8** The realm fence holds at the edge. A **customer** token on a
  `/protected/` route dies as wrong-issuer before any service role logic —
  `/protected/` rides `jwt-edge-staff` (staff issuer). Asserted as **K4.8**.
  **Want 401.** A 403 means the edge let it through and a service rejected it —
  weaker than the contract, and a finding.

- [ ] **K4.11 The edge rate limiter holds, in both directions.** Added
  2026-08-22. This audit had never mentioned rate limiting at all, and the gap
  mattered more here than on compose: the compose edge allows 50/s and tells you
  a 429 is a finding, while this one was configured at **2/Second per instance**
  — roughly 4/s across two replicas, shared by every client, identity and route,
  because the catch-all rule has no client dimension. A single page fanning out
  parallel calls could exhaust it and see its own 429, and no row would have
  caught that.
  ```bash
  make e2e-ratelimit GATE=kind
  ```
  **Want:** nothing limited below the ceiling, and above it a **429** carrying
  `X-RateLimit-Limit`, `-Remaining` and `-Reset` (draft-03) so a client can back
  off correctly. The ceiling was raised to **25/Second** per instance (~50/s
  fleet-wide, matching compose) on 2026-08-22 — see
  [ADR-045 § History](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-045-local-first-edge-rate-limiting/#history).
  **FAIL:** limited *below* the ceiling means `btp-api.yaml` and
  `scripts/k6/lib/config.js` disagree about the number. Never limited *above* it
  means the policy is not attached to the route — the limiter is absent, not fast.
  > A second rule cannot be used to exempt a caller: Envoy Gateway applies every
  > matching rule and rejects if any triggers, so `clientSelectors` can only ever
  > make a subset stricter. Raising the ceiling means changing the number.

- [ ] **K4.9** **💤 Not runnable since 2026-08-21 — MCP is off** (see
  [K3.6](#k3-admission-secrets-isolation); the HTTPRoutes are commented out too,
  so these hostnames have no route at all). All four MCP servers answer **through
  their gateway hostname**.
  ```bash
  for h in vm-mcp vl-mcp flux-mcp grafana-mcp; do
    printf '%-12s ' "$h"
    curl -sk -o /dev/null -w '%{http_code}\n' "https://$h.duynh.me/mcp"
  done
  ```
  A 405/406/400 on a bare GET is fine — these are Streamable-HTTP endpoints, not
  browsable pages; what matters is that the edge routed to a live backend rather
  than answering 404 (no route) or 503 (no endpoints).
  **FAIL:** 404, 503, or a connection error. **A 403 from `grafana-mcp`
  specifically is its own signature:** `mcp-grafana` validates the `Host` header
  on every route and defaults to localhost only, so the gateway hostname must
  appear in **both** `--allowed-hosts` (in
  `controllers/mcp/grafana-mcp.yaml`) and the HTTPRoute's `hostnames:` — those two
  lists are kept in step by hand and drift silently. The servers also sit behind
  the `admin-cidr-internal` SecurityPolicy (deny by default, private CIDRs only),
  so a 403 from *outside* a private CIDR is the policy working.

- [ ] **K4.10** **An order completes, and nobody touched anything to make it.**
  Added 2026-08-22 with [ADR-054](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-054-temporal-worker-controller/).
  Until then **no row in this audit confirmed an order** — K4.6 signed in and looked at
  a catalog, and K5's preamble opened a checkout session without confirming it. So the
  whole gate could go green while the order saga had never run on a cluster, which is
  precisely what the Worker Controller changed and therefore what is most worth proving.
  The Compose audit has this as A10; the cluster had nothing.
  Asserted as **SG.1–SG.4** by `make e2e-saga GATE=kind`, which needs no
  `kubectl` at all — see the note below. The hand-driven form is in
  [Diagnostics](#diagnostics).
  **Want:** `Status COMPLETED`, and the versioning block showing `Behavior Pinned`
  with `DeploymentName` **`order/order-fulfillment`** and a `BuildId` equal to the
  `CURRENT` that [K1.7](#k1-bring-up) read. That build id is the controller's derived
  value — not the image tag, and written down nowhere in git.
  **FAIL, and what each shape means:**
  - Order stuck `pending`, workflow `Running` with no progress → the old K1.7 failure
    is back. Read `kubectl -n order get wd order-fulfillment` for an empty `CURRENT`
    before suspecting the saga.
  - `Behavior` absent, or `DeploymentName` the bare `order-fulfillment` → the pod is
    polling unversioned. The worker log settles it: `worker versioning off` means the
    identity never reached the process.
  - A 5xx at `confirm` is an application failure, not a versioning one — that is what
    `OrderSagaNotCompleting` and K5 are for. Do not re-derive it here.
  > **Run no Job before this row.** The point is not that an order *can* complete —
  > Compose already proves that — but that it completes on a cluster built from zero
  > with no human step in between. Running the retired activation Job "just in case"
  > destroys the only evidence this row exists to collect.

  > **Now a single command: `make e2e-saga GATE=kind`.** It arms stock through the
  > staff receipt endpoint, drives the funnel, then polls the Temporal UI's JSON
  > API until the workflow is terminal and asserts `COMPLETED`, `Pinned`, the
  > composed `DeploymentName`, a build id equal to the deployment's **Current**,
  > and no half-finished ramp — SG.1 through SG.4, no `kubectl exec` anywhere.
  > Arming the stock is not incidental: a single SKU carries finite seeded stock,
  > so a repeated run eventually meets `insufficient stock to reserve` and the
  > saga fails, correctly refusing to oversell. Unarmed, this row would decay run
  > over run and read as a broken saga. The commands above remain the diagnostic
  > for a run the suite reports as failing.

---

- [ ] **K4.12** The dark launch is dark (RFC-0030 phase 8). `analytics` runs
  with no HTTPRoute and no Admin navigation: the edge answers **404** for its
  path, a pod in another app namespace cannot reach it (deny-all plus the
  envoy-gateway-only ingress rule), and only a port-forward reaches the
  Service. The commands need GNU `date` (`date -u -d`), so run them on Linux or
  with coreutils on macOS. Through that port-forward the guard chain and the contract hold
  exactly as on compose, and the two drills meet their clocks.
  **The edge-404 check applies only before the route lands (phase 8).** Once
  `api-analytics-protected` exists (phase 9, on `main` since 2026-10-23) the
  edge answers a tokenless call **401** — that is K4.13's assertion, and a 401
  here on a rerun is not a FAIL. The probe-pod check stays valid after phase 9:
  the route does not change the namespace's NetworkPolicy, whose only ingress
  is from `envoy-gateway`.
  ```bash
  curl -sk -o /dev/null -w '%{http_code}\n' "https://gateway.duynh.me/analytics/v1/protected/commerce/overview?currency=USD&from=$(date -u -d '7 days ago' +%F)&to=$(date -u +%F)"
  # want 404 before phase 9 only; after the route lands, skip (K4.13 owns it)
  kubectl -n checkout run -it --rm --restart=Never --image=curlimages/curl:8.17.0 probe -- \
    curl -s -m 5 -o /dev/null -w '%{http_code}\n' http://analytics.analytics.svc.cluster.local:8080/health
  # want a timeout (exit 28), not 200
  kubectl -n analytics port-forward svc/analytics 18080:8080 &
  GATE=kind ANALYTICS_BASE=http://127.0.0.1:18080 make e2e-analytics-api
  GATE=kind ANALYTICS_URL=http://127.0.0.1:18080 scripts/analytics-freshness-drill.sh
  GATE=kind ANALYTICS_URL=http://127.0.0.1:18080 scripts/analytics-failure-drill.sh
  ```
  Performance (G8.5): Kind carries real CDC data now, so the one-million-fact
  measurement runs on a disposable ClickHouse with the same views
  (analytics-service#4 harness); on Kind, 50 overview calls each on 7-, 30- and
  90-day windows, then
  ```sql
  SELECT quantile(0.95)(query_duration_ms), max(memory_usage)
  FROM system.query_log WHERE user = 'analytics_reader' AND type = 'QueryFinish' AND event_time > now() - INTERVAL 15 MINUTE
  ```
  **Want:** p95 ≤ 500 ms, max memory ≤ 512 MiB, the ClickHouse pods' restart
  count unchanged, and the API totals equal to the same sums run as `default`.
  **FAIL:** a 200 at the edge before phase 9 or from the probe pod at any
  time,
  any A25-shaped assertion failing, a drill transition off its clock, or a
  performance bar missed.

- [ ] **K4.13** The analytics route holds at the edge (RFC-0030 phase 9).
  Once `api-analytics-protected` and its `jwt-edge-staff` policy exist:
  tokenless **401** at the edge, a customer-realm token **401 wrong-issuer**,
  `duyne-viewer` **403 `FORBIDDEN`** (a valid staff login without the role),
  `duyne` **200** with the contract. Asserted as **K4.13**.
  ```bash
  make e2e-analytics-api GATE=kind
  ```
  **FAIL:** a 403 for the customer token (the edge let it through), or any
  assertion in the row.

- [ ] **K4.14** The Admin page shows the server's verdict (RFC-0030 phase 9).
  In the browser, `duyne` reaches `/analytics` from the eighth navigation item
  and sees the freshness region with three source lags, formatted money, the
  trend and the funnel; with the three pg_cron heartbeat jobs paused
  (`UPDATE cron.job SET active = false …`, as
  `GATE=kind scripts/analytics-freshness-drill.sh` does) the banner reads
  **Delayed data** after ~2.5 min and the **unavailable** state with Retry
  after ~5.5 min, fresh again within a minute of resuming them;
  `duyne-viewer` lands on `/forbidden`. Same shape as compose B11, against
  `https://backoffice.duynh.me`.
  **FAIL:** a figure shown while the API answers 503, or a rendered page for
  the role-less account.

## K5: The four signals

> **K5.2 to K5.9 are asserted by `make e2e-smoke GATE=kind`** together with the K4
> rows. K5.7 and K5.9 also have `kubectl` checks, which stay by hand. The suite drives its own traffic first and waits for the
> spans to land, which is a step this section used to leave to the reader: a
> coverage row reads a store that lags the traffic, and `review` in particular is
> only reachable through product's fan-out, so a run that lists products leaves
> it with no span and the row fails for a reason that has nothing to do with
> telemetry.

The Compose audit's Phase C, re-pointed at the cluster. Local patches the edge
`samplingRate` to **100**, so trace results here are deterministic.

Drive some traffic first, and tag it so later rows can find one request. **This
preamble is only needed for the rows that are still hand-run** — K5.1 reads
ClickHouse through a port-forward and needs a tagged request to look for.
`make e2e-smoke GATE=kind` drives its own traffic and waits for it to land, so
K5.2-K5.9 do not depend on what you type here.
```bash
TAG=$(date +%s)
curl -sk -o /dev/null "https://gateway.duynh.me/product/v1/public/products?audit=$TAG"
# One public GET is NOT enough. It reaches product and nothing else, which
# leaves inventory, checkout and the east-west gRPC legs cold -- and a cold
# service is indistinguishable from an uninstrumented one, because OTel only
# materialises a series after the first call. Drive a real checkout session too:
# it is the cheapest call that exercises gRPC, and it is what K5.5's rpc_* leg
# and K5.2's coverage list actually depend on.
CA=/tmp/homelab-ca.crt
kubectl -n cert-manager get secret homelab-ca-secret -o jsonpath='{.data.tls\.crt}' | base64 -d > $CA
TOK=$(KC_URL=https://id.duynh.me KC_CACERT=$CA KC_REDIRECT=https://local.duynh.me/ \
      USERNAME=alice PASSWORD=password123 local-stack/scripts/keycloak-token.sh | tail -1)
curl -sk -X POST "https://gateway.duynh.me/checkout/v1/private/checkout/sessions" \
  -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' -d '{}'
sleep 45   # OTLP export is 15s; give the collector and the stores a flush
```
> Measured on 2026-08-21: before the checkout call,
> `rpc_server_call_duration_seconds_count{service_name="inventory"}` returned
> **NO SERIES** and `inventory` was **absent** from the trace service list. After
> one session: `= 1`, and `inventory`, `checkout` and `checkout-worker` all
> appeared. The row had looked like a missing-instrumentation defect for two
> audits; it was a cold service.

- [ ] **K5.1 Traces — the edge is the root and the chain is unbroken.**
  Port-forward ClickHouse (no route, by design), then:
  ```sql
  SELECT ServiceName, SpanName, SpanKind, ParentSpanId != '' AS has_parent
  FROM otel.otel_traces
  WHERE TraceId = (SELECT TraceId FROM otel.otel_traces
                   WHERE SpanAttributes['http.url'] LIKE '%audit=<TAG>%' LIMIT 1)
  ORDER BY Timestamp FORMAT PrettyCompact
  ```
  **Want:** the edge's `ingress` with `has_parent = 0` first, then the service's
  Server span with `has_parent = 1`.
  **FAIL:** two roots, or a service Server span with no parent — propagation is
  broken. This is a **cluster-only** assertion: the edge span comes from Envoy
  Gateway's own OTLP exporter with W3C + ParentBased sampling, a component
  local-stack runs standalone and configures differently.

- [ ] **K5.2 Traces — coverage.** The ten commerce services plus the edge appear in
  the trace store; `auth` is absent. `analytics` is not in the list: K5.11 covers
  it. Asserted as **K5.2**, which also drives
  the traffic first: `review` is only reachable through product's fan-out, so a
  run that never calls it leaves it with no span and the row fails for a reason
  that has nothing to do with telemetry.

- [ ] **K5.3 Logs — both legs, and correlation.** The OTLP leg is the services'
  own tee; the Vector leg carries containers with no SDK.
  Asserted as **K5.3** — both counts must be non-zero.
  > **Both examples changed on 2026-08-24, for different reasons.** The OTLP leg
  > now reads **`product`** instead of `cart`: nothing in this gate's drive step
  > touches cart (it needs an authenticated session), so the row only passed when
  > the saga or staff suite happened to have run inside the 45-minute window —
  > the same "a row must drive what it asserts" defect K5.2 had with
  > user-service. The Vector leg now reads a **CloudNativePG container** instead
  > of the edge: [ADR-060](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-060-envoy-access-log-transport/)
  > gave Envoy Gateway an OpenTelemetry access-log sink and labelled its pods
  > `platform.duynhlab.dev/otlp-logs=true`, so **Vector no longer tails the edge
  > at all** — it is an example of the OTLP leg now. The note below is kept
  > because its lesson outlived its subject.
  **FAIL:** both empty at once is **one** failure (the Vector leg), not two. Vector
  runs as a DaemonSet in `kube-system` and has no Compose twin at all, so this row
  is the only place it is exercised.
  > **The Vector-leg query was wrong twice over until 2026-08-21, and each error
  > alone made the row unpassable.** It selected `_stream:{service="gateway"}`,
  > but Vector sets `service` from `pod_labels.app` and falls back to the **pod
  > name** — there has never been a `gateway` value to match; select the stream by
  > `namespace` + `container_name`, which survive pod churn. And it filtered on
  > `upstream_cluster` / `route_name` as **fields** while Vector left the access
  > log as an unparsed JSON string in `_msg`, so the field predicates matched
  > nothing even once the right pods were selected. Both are fixed (#850 and the
  > PR carrying this note); the failure mode to remember is that a row can be
  > written so that it cannot pass, and reads exactly like a broken platform.
  > Note also **which pod** must appear. Envoy Gateway runs two deployments: the
  > control plane (`envoy-gateway-*`, tab-separated text) and the data plane
  > (`envoy-envoy-gateway-platform-*`, the JSON access log). Only the second
  > carries this evidence, and on Kind it is pinned to the **control-plane node**
  > by `clusters/local/envoy-gateway-config.yaml` — so Vector needs its
  > control-plane toleration (#850) or the row fails while the control plane's own
  > logs arrive normally and make the namespace look healthy.
  >
  > **Historical since ADR-060** — the edge is no longer on the Vector road, so
  > none of the paragraph above decides this row any more. To read edge access
  > logs now, query the OTLP stream, and note that the JSON format lands its keys
  > as **attributes** rather than a body: VictoriaLogs shows `missing _msg field`
  > and free-text search returns nothing, which looks exactly like data loss.
  > `_stream:{"service.name"="platform.envoy-gateway"}` returns them intact.

- [ ] **K5.4 Metrics — worker telemetry identity (regression check).**
  Two series, different `k8s_pod_name`, for the API and the worker:
  Asserted as **K5.4**.
  **Want:** `order`, `order-worker`, `checkout` and `checkout-worker` each present
  as **separate** `service_name` values, each with count **≥ 1**.
  `order-worker` above 1 is expected whenever a version is inside its
  `sunset.scaledownDelay` window — two versions of one worker are two processes with
  one `service_name`, which is the very thing `service_version` exists to split:
  — and the suite asserts that split too, so a second version inside its sunset
  window reads as two `service_version` values rather than as a duplicate.
  **FAIL:** a worker missing entirely, or an `order-worker` series whose
  `service_version` matches neither `CURRENT` nor an entry in
  `status.deprecatedVersions` — that is a real collision, not a drain.
  > **This row used to be the reason the audit existed, and its premise turned out
  > to be false.** On Compose, `order` and `order-worker` published under an
  > identical identity and overwrote each other's series — an alternating value
  > (`78 84 84 78 78 84…`) against a steady single-process service. VictoriaMetrics
  > promotes only `service.name, service.version, k8s.namespace.name,
  > k8s.pod.name, deployment.environment.name`, and Compose set no k8s attribute.
  > The 2026-08-17 run settled it: **there is no collision on the cluster**, and
  > not because `k8s.pod.name` disambiguates, but because `service.name` already
  > differs — the order worker's manifest (then `order-worker-2-4-0.yaml`, now the
  > `WorkerDeployment` in `order-worker.yaml`) and
  > `checkout-worker.yaml` set `OTEL_SERVICE_NAME: order-worker` /
  > `checkout-worker` (and `service.instance.id` in
  > `OTEL_RESOURCE_ATTRIBUTES` besides). The collision was Compose-only, rooted in
  > two `compose.yaml` lines that gave each worker its service's
  > `OTEL_SERVICE_NAME`. `docs/observability/instrumentation/metrics.md` is correct for the cluster, and the
  > fix once proposed here — `service.instance.id` in `obsx` plus adding it to
  > VM's `promoteResourceAttributes` — is **not needed**. Fixed in #794. What
  > remains is this cheap regression check.

- [ ] **K5.5 Metrics — the legs that fail independently.**
  Asserted as **K5.5** — one check per leg, so a dead exporter names itself
  instead of hiding behind three healthy ones.
  Six legs: app HTTP semconv (OTLP ingest), app gRPC semconv, the Temporal SDK,
  the edge's own Envoy stats, the Envoy Gateway control plane's scrape
  (`up{job="envoy-gateway-controller"}`, because its own families appear only
  after it has translated a Gateway), and the `span_metrics` **connector** — the one leg
  derived from spans rather than emitted by an SDK, so it survives an SDK metrics
  outage and dies with the traces pipeline.
  > **Check a series name against a live store.** The Temporal leg reads
  > `temporal_workflow_endtoend_latency_seconds_bucket`. On 2026-08-21 the workers ran
  > an older SDK that emitted the name without `_seconds`, so the leg reported
  > `NO SERIES`, indistinguishable from a dead exporter. Both workers emit the
  > `_seconds` name since
  > [ADR-063](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-063-temporal-otel-v2/).

  `inventory` has only a `/protected/` HTTP route at the edge, and the services call
  it over gRPC, so its `rpc_*` count is the leg that proves that traffic is
  instrumented.
  **The spanmetrics leg is live on the cluster now.**
  [ADR-057](https://knowledge-base.duyne.workers.dev/docs/decisions/adr/ADR-057-span-metrics-in-collector/) added the
  `span_metrics` **connector** to `otel-collector.yaml`, so
  `spanmetrics_calls_total` and `spanmetrics_duration_milliseconds_*` are real
  cluster series — measured at 421 series / 5473 buckets on a seeded Kind run.
  This replaced Tempo's metrics-generator, which went away with Tempo
  ([RFC-0027](https://knowledge-base.duyne.workers.dev/docs/decisions/rfc/RFC-0027/)); the old note here said the
  connector existed "only in `local-stack/compose.yaml`", which is no longer true.
  Both boards now exist cluster-side too (`red-spanmetrics`,
  `otel-collector-health`), so the series have a consumer and **K5.7** checks
  their datasource references like any other board. Porting them needed one
  non-obvious fix worth remembering: the collector board's 26 selectors said
  `job="otel-collector"`, but the Helm release names the cluster scrape job
  **`otel-collector-opentelemetry-collector`** — the literal matched nothing and
  every panel would have rendered empty. They use `job=~".*otel-collector.*"`
  now, the same selector `OtelCollectorDown` uses.

- [ ] **K5.6 Profiles.** Pyroscope carries the ten commerce services; `auth` is
  absent. `analytics` is not in the list.
  Asserted as **K5.6** (Connect-RPC `LabelValues` over a one-hour window).

- [ ] **K5.7 Dashboards resolve, not merely load.** The cluster's dashboards are
  **`GrafanaDashboard` CRs** from
  `kubernetes/infra/configs/observability/grafana/dashboards/` plus
  **`GrafanaManifest` CRs** from the dashboards-as-code artifact
  (`clusters/local/grafana-dashboards-as-code-dashboards.yaml`, whose Kustomization
  health-checks each board). The Grafana Operator reconciles both — a delivery path
  Compose does not have. Three assertions, in
  order:

  1. **Every CR reconciled.** Derive the expected count from git rather than
     writing a number here:
     ```bash
     D=kubernetes/infra/configs/observability/grafana/dashboards
     grep -h -c '^kind: GrafanaDashboard' $D/*.yaml | paste -sd+ - | bc   # 25 on 2026-12-29
     # ...plus any chart-provisioned CR. Kyverno's chart renders its own
     # (`grafana.grafanaDashboard.create`), so the cluster holds 26 while git
     # holds 25 — the git figure is a floor, not the expected total.
     kubectl -n monitoring get grafanadashboards
     kubectl -n monitoring get grafanadashboards -o json | jq -r '
       .items[] | select((.status.conditions[]? | select(.type=="DashboardSynchronized") | .status) != "True")
       | "\(.metadata.name): \(.status.conditions[] | select(.type=="DashboardSynchronized") | .message)"'
     ```
     **FAIL:** any CR named by the last command.
     > **That command named nothing until 2026-08-21, and could not have.** It
     > filtered on `.type=="DashboardSynced"`; the Grafana Operator emits
     > **`DashboardSynchronized`**. Checked across every CR on the cluster, the
     > only condition type that exists is the longer name — so the query matched
     > no element, printed nothing, and read as a clean pass on every previous
     > run. It is now the correct type, and with it the cluster reports
     > **34/34 synchronized**.

  2. **The `url:`-sourced CRs actually fetched.** Of the 25, **9 use
     `configMapRef`** and **16 use `url:`** — those have no local JSON at all and
     fetch at reconcile time. Seven of the 16 are effectively unpinned: two `main` on
     `duynhlab/grafana-dashboards`, two `main` on `fluxcd/flux2-monitoring-example`,
     and three grafana.com `revisions/latest` (`slo-overview`, `slo-detailed`,
     `vector`). The six ClickHouse plugin boards pin a release tag, and the three
     VictoriaMetrics boards pin a numbered revision. A fetch failure or a silent
     upstream edit is a cluster-only failure mode with no Compose twin, and it
     surfaces as a **missing** dashboard rather than a broken one — so it is
     invisible to assertion 3.
     ```bash
     grep -hE '^  url:' $D/*.yaml | wc -l   # the url-sourced CRs, from git
     kubectl -n monitoring get grafanadashboards -o json \
       | jq -r '.items[] | select(.spec.url) | .metadata.name'
     ```
     Cross-check every name that command prints against `/api/search` below; a CR
     that reconciled but fetched nothing still reports Ready.

  3. **Every datasource reference resolves.** A dashboard whose panels name
     `${DS_PROMETHEUS}` without declaring it, or a `"uid"` no datasource carries,
     returns **HTTP 200** and then renders `Datasource … was not found` on **every
     panel** — an error banner, never "No data".
     Asserted as **K5.7** by `make e2e-smoke GATE=kind`, which enumerates the uid
     list from `/api/search` rather than a literal — the cluster's set comes from
     operator CRs and differs from local-stack's. It counts a datasource **name**
     as a legal reference too: older boards write `"uid": "VictoriaMetrics"`,
     which Grafana resolves, and a uid-only view reports those as broken.

     > **Resolved (re-verified 2026-09-30).** The 2026-08-22 finding here — three
     > boards whose references resolved to nothing — is fixed, and the row passes
     > on Kind. `flux-cluster` and `cloudnative-pg` hard-code `"uid":
     > "prometheus"` in panels; `grafana/datasource-prometheus-alias.yaml` now
     > provides a datasource with exactly that uid, so the literal resolves
     > without editing the upstream JSON. `_hAsuzBnz` pointed at `y-Ka8y37k`
     > because it had been exported from a UI import; the ClickHouse plugin
     > boards now come from the plugin repository at a pinned tag
     > (`grafana-dashboard-clickhouse-upstream.yaml`). If a board regresses to this failure, it shows
     > as `Datasource … was not found` on every panel with a green 200 — do not
     > weaken the assertion to make the gate pass.
     **Cluster-specific note:** one committed JSON, `clickhouse-server-engine`,
     carries an `__inputs` block and relies on the CR's
     `spec.datasources[].inputName` → `datasourceName` mapping to substitute it at
     import. Its safety depends entirely on the operator honouring that mapping — so
     a CR that loses its `datasources:` block reproduces the failure with a green 200.
     The four vendored `envoy-gateway/*.json` boards are the inverse: no `__inputs`,
     so their CRs carry no `datasources:` block and they self-resolve via
     `templating.list`.
     **`clickhouse-server-engine` is dual-target, and both earlier readings of it
     were wrong.** 21 expressions read `chi_*` (the Altinity metrics-exporter's
     view of the CHI) and 18 read the engine's own `ClickHouseMetrics_*` /
     `ClickHouseProfileEvents_*` families. The original checklist called the
     `chi_*` panels "empty by design, because nothing here runs that operator" —
     false, the Altinity operator *is* deployed. The correction that replaced it
     then predicted empty `chi_*` panels as the likely finding — **also false.**
     On 2026-08-21 the engine half was empty (914 `chi_*` series, **zero**
     `ClickHouse*`) because nothing scraped the engine's own endpoint. That is
     fixed: `metrics/podmonitors/clickhouse-server.yaml` scrapes it, and on
     2026-09-29 the cluster held 1740 `ClickHouseMetrics_*` and 5043
     `ClickHouseProfileEvents_*` series, so both halves of the board populate.
     Assert both families are non-zero rather than trusting either count; the
     alert expressions on either family are covered in
     [K5.10](#k5-the-four-signals).

- [ ] **K5.8 Alert rules loaded, none firing wrongly.** Group the firing set by
  `severity` — the name alone cannot tell you which of two Sloth variants fired:
  Asserted as **K5.8**, which prints the firing `page`/`critical` names on
  failure so the group-by is not needed by hand.
  **Do not** assert a total count:
  [`alert-catalog.md`](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/alert-catalog/) marks a subset
  **inactive on Kind** for platform reasons.
  **Want:** rules loaded (800 across 195 groups on 2026-08-21), **no `page` and
  no `critical` firing**, and `Watchdog` **present** — it is the dead-man's
  switch, so its absence is the failure, not its presence.
  **Expected on Kind, not a finding:**
  - `CheckoutAvailabilityUnknownSKU` (critical) within 15 minutes of a gate run.
    A21 trips it on purpose with an `Untracked Widget <epoch>` product. Since
    2026-10-05, K5.8 counts the `unknown_sku` events in the alert's 15m window
    and the A21 trap products created in the last 20m. When every event is
    matched by a trap, it prints `attributed to the gate` and does not count
    the alert. One more event than there are traps keeps it urgent and fails
    the row. Before this, every re-run inside the window failed K5.8. Together
    with the 4xx `error-rate` SLO, which mop 0.19.0 removed, that made a second
    run within about 6h fail.
  - `PaymentReconciliationDiscrepancy` (critical) for about an hour after a
    `mockpay` restart, which empties its in-memory ledger (#1209). K5.8 prints
    `attributed to a mockpay restart` and does not count it only when every
    discrepancy in the 1h window is `missing_provider` and mockpay started at
    least 5 minutes after payment. Any other class, or a fresh bring-up where
    both start together, keeps it urgent.
  - Sloth **`severity: ticket`** alerts (the slow-burn variants, 2h/1d and 6h/3d
    windows) firing while the cluster is younger than the window. On 2026-08-21 a
    cluster **1h51m** old had `CheckoutHighLatency`, `KeycloakLoginHighErrorRate`
    and `ReviewHighOverallErrorRate` firing on `ticket` while **every** matching
    `page` variant stayed `inactive` — the shortest ticket window (2h) already
    exceeded the cluster's lifetime, so a couple of client-side 400s dominate the
    ratio. `ReviewHighOverallErrorRate` fired on exactly **two** `400`s.
    Since 2026-09-30 every burn-rate arm also needs at least 10 events in its
    long window ([minimum-events guard](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/slo-burn-rate-alerts/#minimum-events-guard)),
    so this class — and the `page` that `CheckoutHighLatency` raised on 3 slow
    requests out of 8 in six hours on 2026-09-29 — should no longer appear. A
    `page` or `ticket` burn alert firing now means at least 10 events burned.
  - kube-level rows such as `KubePodCPUThrottlingHigh`, which fires on
    `kube-system/kindnet-*` at ~100% throttling. kindnet is Kind's own CNI and
    nothing in this repo sets its limits. Record it and move on.
  - **After running `make e2e-load`**, expect `InventoryGrpcHighErrorRate` on
    `page`. Sustained order load exhausts a SKU's seeded stock, inventory then
    answers `FAILED_PRECONDITION: insufficient stock to reserve`, and the saga
    fails — which is inventory *working*, refusing to oversell. The SLO was
    always meant to exclude that refusal, but until 2026-10-05 its exclusion
    list was spelled `FailedPrecondition` while the label reads
    `FAILED_PRECONDITION`, so it never matched. With the spelling fixed this
    alert should no longer follow a load run; if it does, it is a real fault. `MicroserviceNoSuccessfulRequests` firing alongside it usually means
    a worker was scaled to zero for the backlog drill and never scaled back.
  > The row used to read *"nothing is firing on a healthy stack"*, which is
  > **unachievable by construction** here: `Watchdog` fires by design, and the
  > slow-burn windows cannot be satisfied by a cluster that has just been built.
  > Asserting it guaranteed a false FAIL on every run.

- [ ] **K5.9 Keycloak's own signals.** New surface since the last audit: Keycloak
  emits metrics, tracing and JSON logs, and has a consumer for each.
  The HTTP half is asserted as **K5.9** — the scrape target is `up`, the five
  Keycloak alerts are loaded, and the `keycloak-identity` dashboard answers 200.
  The two delivery checks stay `kubectl`, because that is what they are:
  ```bash
  kubectl -n monitoring get servicemonitor keycloak
  # 2 Sloth SLOs on the keycloak-login service: login-availability (99.9), auth-latency (95)
  kubectl get prometheusservicelevel -A | grep keycloak
  ```
  **FAIL:** `up == 0` for the Keycloak job (the ServiceMonitor reconciled but the
  management port is not exposed), a missing alert, or a
  `PrometheusServiceLevel` that generated no rules. K4.4/K4.5 passing does **not**
  cover this — an identity provider can serve tokens perfectly while emitting
  nothing.

- [ ] **K5.10 Resolve the work explicitly deferred *to this gate*.** Several
  manifests and docs park a question on the Kind bring-up rather than guess at a
  live series name. They are marked in-tree, so the list is a command, not prose:
  ```bash
  grep -rn 'VERIFY-AT-KIND:' kubernetes/
  ```
  The open ones sit in two rule files: `observability/clickhouse-alerts.yaml` and
  `envoy-gateway/alerts.yaml`, both under
  `configs/observability/metrics/prometheusrules/`. Each states its own check. The
  [alert catalog](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/alert-catalog/) lists the alerts they
  belong to. These two are closed, and their answers still explain the rules:

  | Marker | Question | How to answer |
  |---|---|---|
  | ~~`controllers/clickhouse-operator/helmrelease.yaml`~~ ✅ **closed 2026-08-21** | Does the chart's ServiceMonitor scrape **both** surfaces, or only one? | **Both, and the question's premise was wrong.** The chart renders one ServiceMonitor with **two `endpoints[]`**, split by **port** rather than path — `port=ch-metrics` (exporter, the CHI view) and `port=op-metrics` (operator control plane), both `path: /metrics`. `/chi` is not a second path on one port. The hand-rolled ServiceMonitor this row specified is **not needed**, and it was never the cause of anything: 914 `chi_*` series are present. |
  | ~~`prometheusrules/observability/clickhouse-alerts.yaml` ×3~~ ✅ **closed 2026-08-22** | The real series names: the fetch-error counter, `PartsActive` casing, and the event-counter names (`RejectedInserts`, …) | **920 `chi_*` series live; two markers were right, one was worse than expected.** `chi_clickhouse_metric_fetch_errors` **does** exist (an earlier note in this repo said it did not — that was wrong) and `chi_clickhouse_metric_PartsActive` is exactly right. But **three of the four event-counter alerts named series that do not exist** — `event_{RejectedInserts,FailedInsertQuery,FailedMerges}`, and a search for `Failed` across all 920 returns nothing, so there was nothing to re-point them at. They are **deleted**: an expression that cannot fire reads as coverage. `ClickHouseInsertsDelayed` moved to `chi_clickhouse_metric_DelayedInserts` with `> 0` instead of `rate()` (gauge, not counter). The parts→delay→reject chain keeps its first two links. |

  These are **not optional**: a rule whose expression names a series that does not
  exist loads cleanly, never fires, and is indistinguishable from a healthy alert
  in [K5.8](#k5-the-four-signals). That is precisely the failure this gate exists
  to catch, and it is why the marker convention was invented rather than the
  expressions being guessed.
  **FAIL:** a marker left unanswered after a successful bring-up. Answer it in a
  follow-up PR that also deletes the marker; record which ones you closed in the
  evidence block.

---

- [ ] **K5.11** Analytics signals, idle and busy (RFC-0030 / ADR-069). With
  **no** API traffic the sampler's gauges exist per replica; after K4.12's
  calls the DB duration histogram and a complete trace exist; the ClickHouse
  server carries the trace id.
  ```bash
  VM=http://localhost:8428   # port-forward svc/vmsingle (or the Grafana datasource)
  for m in analytics_source_lag_seconds analytics_source_state_ratio analytics_freshness_last_success_time_seconds; do
    curl -s "$VM/api/v1/query?query=count($m{service_name=\"analytics\"})%20by%20(k8s_pod_name)"; echo
  done
  curl -s "$VM/api/v1/query?query=sum(analytics_source_state_ratio{service_name=\"analytics\"})%20by%20(k8s_pod_name,analytics_source_name)"   # every value 1
  curl -s "$VM/api/v1/query?query=count(db_client_operation_duration_seconds_count{service_name=\"analytics\",db_system_name=\"clickhouse\"})"
  ```
  Then scale `analytics` to 2 and repeat: two `k8s_pod_name` values per gauge,
  the one-hot sums still 1, and the series count per replica at or under the
  **376** budget (3 lag + 12 state + 1 last-success + ≤360 DB).
  Trace ancestry and server-side correlation: the same SQL as compose C23
  against `otel.otel_traces` and `system.opentelemetry_span_log` on the CHI
  (the span log, not `query_log`, is where ClickHouse records the client's
  trace id).
  **FAIL:** a gauge missing at idle, a one-hot sum other than 1, a replica
  whose series collide (same `k8s_pod_name`), or a trace whose client span is
  missing.

## K6: Evidence and teardown

- [ ] **K6.1** Fill this in and paste it into the pull request or release record.

```markdown
## Kind E2E audit — YYYY-MM-DD

Cluster: kind `homelab`, 4 nodes, `kindest/node:<version>`
Host: <macOS + podman | Linux + Docker>, arch <arm64|amd64>
Revision: <sha on main>   Pins asserted: <the tags in kubernetes/apps/ at that sha>
Preconditions: Compose gate <link/date> · tags pinned · previous cluster torn down

| Group | Rows | Result | Evidence |
|---|---|---|---|
| K0 machine | 8 | | tools present; ports free; N/N route hostnames resolve; multi-arch legs |
| K1 bring-up | 8 | | `make up` <time> exit 0; N/N Kustomizations Ready; seed 8/8; worker version Current |
| K2 delivery | 7 | | image↔pin table N/N exact; `auth` absent; 8/8 ResourceSets Ready |
| K3 admission/secrets | 14 | | no exception registered, 0 failing resources; OpenBAO self-unsealed; K3.4 252/252; K3.6 not run while MCP is off; K3.7 guards report, 0 drift; K3.8–K3.9 db-authz 10/10; K3.13 CDC path up; K3.14 slots failover/synced |
| K4 edge/identity | 15 | | 301 → 200; issuer `CN = homelab-ca`; both realms; both browser flows |
| K5 signals | 11 | | traces rooted at edge; both log legs; N/N dashboards resolve; N VERIFY-AT-KIND markers closed |
| K6 wrap | 3 | | `make down` removes cluster **and** registry |

**Image ↔ pin comparison (K2.2), one line per workload:**

    <workload>  pinned <tag>  running <tag>  ✓

**Findings:** <one line each, with the PR or follow-up that files it>

**Decision: ELIGIBLE | BLOCKED**
Rows not run: <list, with why> — outstanding, not passed.
```

- [ ] **K6.2** Every finding is filed — as a fix PR, or as an issue in homelab when
  the work outlives the audit ([work tracking](work-tracking.md)). A finding discovered here and left only in the evidence block is a
  finding that dies. Add it to [Kind audit history](#kind-audit-history) once resolved, so
  the next audit inherits the knowledge instead of rediscovering it.

- [ ] **K6.3** `make down` — deletes the cluster **and** the registry container,
  so all pushed OCI artifacts go with it. A later bring-up must re-run
  `flux-push`, which `make up` does for you. On podman, the two K0.1 sysctls are
  also gone once the machine stops.

---

## Deliberately not in scope

- **Re-running Phase A/B of the Compose audit.** It proved the application
  contract against this exact service code. Repeating it on Kind costs hours and
  raises confidence by roughly nothing. K4.6/K4.7 are *not* that re-run — they
  exercise the real edge, self-signed TLS and a cluster-derived `iss`, which
  Compose has no equivalent for.
- **Asserting the full alert catalogue.** Part of it is inactive on Kind by
  design; a count assertion would fail a healthy cluster.
- **Treating `make flux-sync` as "synced".** It reconciles the three OCI sources
  that `make flux-push` publishes and every Kustomization that is not suspended. It
  pushes nothing: `make sync` pushes your working tree first.
- **Fixing the two isolation scripts' drift in place.** K3.4 and K3.5 record it; the fix
  belongs in its own PR so the audit's evidence stays about the cluster.
- **Prod.** `kubernetes/clusters/production/` is a stub. This runbook is the local
  Kind gate only.

## Diagnostics

Commands the suite replaced, kept because they are the right thing to have in
your hand when a row fails: they show one request in isolation, which a suite
deliberately does not.

These are **not** the gate. A status code read by eye cannot fail a release, and
one row here had been unpassable for weeks before anything noticed (K4.3).

**A staff token, and one protected call** (K4.5s). Run it under `bash`: zsh sets
`USERNAME` itself to the OS user, so under zsh the assignment is ignored and the
script logs in as whoever is at the keyboard.

```bash
KCT="local-stack/scripts/keycloak-token.sh"
AT_STAFF=$(KC_URL=https://id.duynh.me KC_INSECURE=1 \
  KC_REALM=duynhlab-staff KC_CLIENT_ID=admin-portal \
  KC_REDIRECT=https://backoffice.duynh.me/ \
  USERNAME=duyne PASSWORD='p@ss1234' bash $KCT)
curl -sk -o /dev/null -w '%{http_code}\n' -H "Authorization: Bearer $AT_STAFF" \
  https://gateway.duynh.me/inventory/v1/protected/balances
```

**The full checkout funnel** (K4.10). Prefer the live CA over skipping
verification — cert-manager mints a new one on every bring-up, so the committed
copy cannot validate a fresh cluster.

```bash
CA=/tmp/homelab-ca.crt
kubectl -n cert-manager get secret homelab-ca-secret -o jsonpath='{.data.tls\.crt}' | base64 -d > $CA
AT=$(KC_URL=https://id.duynh.me KC_CACERT=$CA KC_REDIRECT=https://local.duynh.me/ \
     USERNAME=alice PASSWORD=password123 local-stack/scripts/keycloak-token.sh | tail -1)
B=https://gateway.duynh.me
curl -sk -o /dev/null -X DELETE $B/cart/v1/private/cart -H "Authorization: Bearer $AT"
curl -sk -o /dev/null -X POST $B/cart/v1/private/cart -H "Authorization: Bearer $AT" \
  -H 'Content-Type: application/json' \
  -d '{"product_id":"1","product_name":"Wireless Mouse","product_price":29.99,"quantity":1}'
SID=$(curl -sk -X POST $B/checkout/v1/private/checkout/sessions -H "Authorization: Bearer $AT" \
      | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
curl -sk -o /dev/null -X PUT $B/checkout/v1/private/checkout/sessions/$SID/address \
  -H "Authorization: Bearer $AT" -H 'Content-Type: application/json' \
  -d '{"full_name":"Alice","line1":"1 Main St","city":"HN","country":"VN"}'
curl -sk -o /dev/null -X PUT $B/checkout/v1/private/checkout/sessions/$SID/shipping \
  -H "Authorization: Bearer $AT" -H 'Content-Type: application/json' -d '{"shipping_method":"standard"}'
curl -sk -o /dev/null -X PUT $B/checkout/v1/private/checkout/sessions/$SID/payment \
  -H "Authorization: Bearer $AT" -H 'Content-Type: application/json' -d '{"payment_method_token":"tok_visa_ok"}'
OID=$(curl -sk -X POST $B/checkout/v1/private/checkout/sessions/$SID/confirm \
      -H "Authorization: Bearer $AT" -H "Idempotency-Key: k410-$(date +%s)" \
      | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d.get("order_id") or d.get("id"))')
echo "OID=$OID"; sleep 15
kubectl -n temporal exec deploy/temporal-admintools -- \
  temporal workflow describe --workflow-id "order-fulfillment-$OID" --namespace mop \
  | grep -E '^  Status|Behavior|DeploymentName|BuildId'
```

---

**Who calls a deprecated API.** `apiserver_requested_deprecated_apis` says an API
was used, not by whom, and most clients never log the deprecation warning header.
`apiserver_request_total{resource="…"}` splits it by verb and scope, which
separates writers (usually the control plane) from informers (LIST/WATCH). To name
the client, audit only that resource on the Kind API server for a few minutes.
Restarting the apiserver makes every informer re-LIST, so a short window catches
them all. Controllers that lose their lease exit and come back through
CrashLoopBackOff; that is expected, and Flux settles again within minutes.

```bash
C=homelab-control-plane
docker exec $C sh -c 'cp /etc/kubernetes/manifests/kube-apiserver.yaml /root/kas.bak
mkdir -p /etc/kubernetes/audit && cat > /etc/kubernetes/audit/policy.yaml <<EOF
apiVersion: audit.k8s.io/v1
kind: Policy
omitStages: ["RequestReceived"]
rules:
  - level: Metadata
    resources: [{group: "", resources: ["endpoints"]}]   # the API under suspicion
  - level: None
EOF'
# add to the static pod: --audit-policy-file=/etc/kubernetes/audit/policy.yaml,
# --audit-log-path=/var/log/kubernetes/audit.log, and hostPath mounts for both dirs
docker exec $C cat /var/log/kubernetes/audit.log | jq -r \
  '[.user.username, (.userAgent|split(" ")[0]), .verb,
    (if .objectRef.namespace then "ns" else "cluster" end)] | @tsv' | sort | uniq -c | sort -rn
# revert: restore /root/kas.bak over the manifest, delete the policy and log dirs
```

Measured on 2026-09-29 (`endpoints/v1`, Kubernetes 1.35.8):

| Client | Requests | Fix |
|---|---|---|
| `monitoring:vmagent-victoria-metrics` | LIST/WATCH, namespace- and cluster-scoped | `VM_VMSERVICESCRAPEDEFAULT_ENFORCEENDPOINTSLICES=true` on the VM operator, so the 35 converted scrapes render `role: endpointslice` |
| `monitoring:pyroscope` | WATCH `pyroscope-headless` | `metastore.address: dnssrvnoa+_grpc._tcp.pyroscope-headless…` instead of the chart's `kubernetes:///` (the metastore client accepts only `kubernetes:///`, `dnssrvnoa+` or static peers; `dns:///` never became ready) |
| `endpoint-controller`, `kube-controller-manager`, `system:apiserver` | writes and reads | none: the control plane maintains Endpoints itself |

## Kind audit history

### 2026-10-23/24: the CDC half on a cold bring-up (RFC-0030 phases 1-7)

Rows K3.13 and K3.14 were written from this run; the rest of the audit was not
repeated. Two cold `make down && make up` runs from main: the first, on
`55f64dfd`, found the `databases-local` deadlock (CDC grants and publications
naming app tables); the second, on the fix branch merged as #1378, needed no
manual step.

| Check | Result |
|---|---|
| Kustomizations | all Ready, none stuck; `databases-local` Ready once the service pgroles policies named no app table |
| CDC (K3.13) | publications applied after the migrations; `peerdb-bootstrap` created the three mirrors after the bootstrap CronJob's grants and admitted all three; `analytics-views` Complete; `cdc-source-check` and `cdc-target-check` PASS, cron 30/30 |
| Slots (K3.14) | `failover = t` from creation, 3/3 synced on both standbys |
| analytics-service | Ready (its `/ready` reads a serving view) |
| Drills (CDC hub) | G7.1–G7.8 PASS on the warm cluster before it |

Evidence: homelab pull request 1378, comment 6369732869.

### 2026-10-23: analytics dark launch, edge route and Admin page (RFC-0030 phases 8-9)

Cluster: kind `homelab`, Kubernetes 1.35.8, fresh
Host: Linux + Docker (`/var/lib/docker` on ZFS), arch amd64
Revision: `feat/rfc0030-dark-launch` (#1360) at `16f433a2` on top of `main`
`540d99b1`; **DR replica off** (working-tree patch, not committed), so 29
declared + `flux-system` = 30 Kustomizations. Images asserted:
`analytics-service:sha-8e4667f` (main `8e4667fb`, signed) and
`admin-service:sha-bae236d` (main `bae236db`; its main build fails Trivy,
admin-service#52, so the image is **unsigned**).
Preconditions: compose gate on the same trees passed A25 25/25, both drills,
B11, C4/C6/C12/C16 on all eleven services, C23 and C22 (0 violations) on
2026-10-22 · scope is the RFC-0030 rows (K3.12, K4.12–K4.14, K5.11) plus
bring-up.

The serving layer is **fixture-backed** (`scripts/analytics/serving-fixture.sh`,
PeerDB's table shape, CDC not deployed); every row below reads it.

| Group | Result | Evidence |
|---|---|---|
| K1 bring-up | PASS | `make up` exit 0; **30/30 Ready**; `rs-analytics` Ready; `analytics` pod Running on `sha-8e4667f`; 5 Kyverno PolicyReports in `analytics` all `fail=0` |
| K3.12 reader isolation | PASS | `scripts/analytics-reader-sweep.sh` **28/28**: ten `*_live` views readable, ten raw tables refused, INSERT/CREATE/DROP refused, `otel.*`, `pg_stat_ch.*`, `system.query_log` and `SHOW GRANTS FOR default` refused, per-query settings accepted under `readonly=2` |
| K4.12 dark launch | PASS (functional) / **FAIL (G8.5)** | edge 404 before the route; probe pod from `checkout` times out; direct k6 **26/26**; freshness drill stale **+123 s**, unavailable **+303 s**, healthy **+6 s** after restart; failure drill 503 `ANALYTICS_UNAVAILABLE` in 0.28 s, `/ready` 503, `/health` 200, recovered +2 s. Performance on 1M facts: **150/150 calls 503** at ~2.1 s (ClickHouse cancels at the 2 s budget), p95 of the queries that finish 146 ms, CH restarts 0/0/0, memory ≤ 152 MiB — analytics-service#4 |
| K4.13 edge route | PASS | `make e2e-analytics-api GATE=kind` **25/25**: tokenless 401 at the edge, customer token 401 wrong-issuer, `duyne-viewer` 403 `FORBIDDEN`, `duyne` 200 with the contract, 400 matrix, `Cache-Control: no-store` |
| K4.14 Admin page | PASS | `duyne` → `/analytics` from the **eighth** navigation item: freshness region with three lags, five formatted KPIs, the trend and the funnel; heartbeat scaled to 0 → **Delayed data** at +121 s and **Analytics is unavailable** with *Try again* at +302 s (figures hidden), fresh again **+45 s** after scaling back; `duyne-viewer` lands on `/forbidden` ("does not hold the backoffice_admin role") |
| K5.11 signals | PASS | idle: 3 lag + 12 state + 1 last-success gauges per pod; at 2 replicas two `k8s_pod_name` values per gauge, every one-hot sum 1, analytics + DB series **112/376** per replica (the 540 total on the long-lived pod is spanmetrics and `http_server_*`, collector- and middleware-owned); DB duration histogram present; `analytics.overview` trace with the ClickHouse client child and the trace id in `system.opentelemetry_span_log` |

Findings:

1. **G8.5 FAIL — the read path does not scale** (analytics-service#4, view
   cost also on #1333). The `*_live` views recompute `GROUP BY id` +
   `argMax` over every row per call (2.6 s for `count()` on 1M entries vs
   0.03 s with `FINAL`), and `toString()` on both sides of each join defeats
   the typed hash join. Even on the 2,000-order seed each overview query
   costs ~330 ms CPU on the CHI (p95 424–511 ms), so the page answers in
   1.0–1.45 s. `v0.1.0` is not tagged until the owner picks a fix.
2. **Fixture heartbeat versions restarted at 1 per process life**, so after
   any restart the views kept the pre-restart row and the service never left
   *unavailable* (both drills failed at recovery). Fixed in #1360 (`16f433a2`,
   millisecond-timestamp versions, PeerDB's monotonic shape).
3. **The Kind failure drill waited for a rollout that never completes**: with
   `maxUnavailable: 0` a pod whose ClickHouse is unreachable never becomes
   Ready, so the healthy pod keeps serving. The drill now probes the
   replacement pod directly; the fencing itself is correct platform
   behaviour and is worth stating in the ADR-069 runbook.
4. **K4.14 named the Admin host `admin.duynh.me`**; the route is
   `backoffice.duynh.me`. Fixed in the row.
5. `admin-service` main builds fail Trivy on CVE-2026-107891 since
   2026-10-18 (admin-service#52): `sha-bae236d` runs unsigned on Kind.

Rows not run: K4.12's probe-pod check was run once before the route landed;
the alert and dashboard promotion for analytics (`docs/databases/clickhouse/analytics/`)
stays planned.

**Decision: BLOCKED** for the analytics-service tag (G8.5); the route, the
Admin page and the fixture-backed dark launch are ELIGIBLE on their rows.

### 2026-10-16: RFC-0029 fleet gate: every service on the three-role split

Cluster: kind `homelab`, Kubernetes 1.35.8, Kind CLI v0.33.0, fresh
Host: Linux + Docker (`/var/lib/docker` on ZFS), arch amd64
Revision: `feat/rfc0029-product-db-wave2` at `bf75e7e3`, whose `kubernetes/`,
`scripts/` and `local-stack/` trees are identical to `main` at `fe508871`
(#1282 squash-merged that branch); **DR replica off** (working-tree patch, not
committed), so 30 declared + `flux-system` = 31 Kustomizations
Preconditions: compose gate on the same tree passed k6 17/17, A23 for all ten
services, A24 · scope is the RFC-0029 close rows plus `make e2e`

| Group | Result | Evidence |
|---|---|---|
| K1 bring-up | PASS | `make up` exit 0; **31/31 Ready**; `kind-seed.sh` 8/8 (cart and order seed as `<svc>_migrator`); 0 pods outside Running/Completed |
| K3 admission/secrets | PASS | db-isolation PASS with the all-split product-db matrix; K3.7 0 guard alerts firing; K3.8–K3.9 **120/120** (12 per service, ten services); K3.10 `product-db-authz` → `authz applied: roles [product inventory cart order checkout payment] grants []`, `platform-db-authz` → `roles [review user shipping notification] grants [review]`; K3.11 **9/9** policies Ready, every plan `Applied`; no single-role login (`product` NOLOGIN) or `product-db-<svc>-secret` left; all six product-db databases owned by `<svc>_owner` |
| K4/K5 via k6 | PASS, K5.8 excepted | saga 4/4 (9/9), smoke 15/16 (54/55: K5.8 on `CNPGClusterHACritical` for the 1-instance `product-db-replica`), staff 5/5 (59/59), operator 1/1 (26/26) |
| payment via PgDog (ADR-089) | PASS | PgDog serves `CN=pgdog-product.product.svc` issued by `homelab-ca` with both DNS names; payment `sslmode=require` to `:6432`, cart `disable`; every `payment_runtime` server session originates from a PgDog pod; reconciler session advisory lease through PgDog: 7 runs completed, 0 failed, watermark advancing, 0 advisory locks left |
| Drift drill | PASS | `REVOKE SELECT ON payments FROM payment_runtime` restored by pgroles in **26 s** |
| `pg_stat_ch` | PASS | DDL Job Complete, no hand-run `ALTER`; rollups hold every database of both clusters; writer `pg_stat_ch` gets 497 on SELECT; every service and both workers appear under `<svc>_runtime`, `<svc>-migrate` / `<svc>-seed` under `<svc>_owner`, `db-authz` under `authz_admin`; foreign-key checks under the owner (RI triggers run as the table owner) |

Findings:

1. **`db-authz-check.sh` parsed 0 checks for `review` and `user` on its first
   run.** The probe pod waited longer than the script's 120 s for the first
   image pull; the second run passed 120/120. Pre-pull the image or raise the
   wait.
2. **`make e2e` saga fails before `make seed`.** Confirm returns 503 on an
   unseeded catalog (known); seed first.
3. **Empty `application_name` rows in `pg_stat_ch`:** `authz_admin` (pgroles,
   no field upstream), 10 of Keycloak's 13.4k rows (JDBC sets the name after
   connect) and PgBouncer's `auth_query` session. Tracked in #1283.

### 2026-10-15: user, shipping and notification move to the platform (ADR-088, RFC-0029 D2)

Cluster: kind `homelab`, Kubernetes 1.35.8, Kind CLI v0.33.0, fresh
Host: Linux + Docker (`/var/lib/docker` on ZFS), arch amd64
Revision: `feat/rfc0029-d2-platform-db` at `bb3a3010`; **DR replica off**
(working-tree patch, not committed), so 29 declared + `flux-system` = 30
Kustomizations
Preconditions: compose gate on the same branch passed A1–A14, A16–A23 (A23 for
all four platform-db services), B1–B10, C0–C22 · scope is the rows this change
touches; K4/K5 ran only through `make e2e`

| Group | Result | Evidence |
|---|---|---|
| K1 bring-up | PASS, after findings 1–2 | `make up` exit 0; **30/30 Ready**; `kind-seed.sh` 8/8 |
| K3 admission/secrets | PASS | 48/48 ExternalSecrets synced; db-isolation platform-db **105/105** (16 allow / 89 reject), product-db 36/36; K3.7 **5/5**; K3.8–K3.9 **48/48**; K3.10 Job and CronJob Complete, `authz applied: roles [review user shipping notification] grants [review]`; K3.11 three `PostgresPolicy` Ready, no drift |
| K4/K5 via k6 | PASS | saga 4/4 (9/9), smoke 16/16 (55/55), staff 5/5 (59/59), operator 1/1 (26/26) |
| Drift drill | PASS | pgroles reverted a revoke, an extra grant and a default-ACL change within one interval; the Job restored `role=`; a `postgres`-granted membership failed `roles/shipping` alone and fired `KubeJobFailed` ([evidence](../audits/database-authorization-evidence.md#kind-fresh-bring-up-for-d2)) |

Findings:

1. **`databases-local` failed its dry-run.** A rename had turned
   notification's `DatabaseRole` field `superuser` into `supernotification`.
   `make validate` does not check that CRD's schema; fixed in the same PR.
2. **The pgroles policies could not resolve `platform-db-rw`.** The operator
   runs in `pgroles-system`, so the short Service name looked in the wrong
   namespace. The policies now use `platform-db-rw.platform.svc`.

### 2026-10-15: review's authorization moves to the platform (ADR-088, RFC-0029 D1)

Cluster: kind `homelab`, Kubernetes 1.35.8, Kind CLI v0.33.0, recreated twice
for this run (the first bring-up found finding 1)
Host: Linux + Docker (`/var/lib/docker` on ZFS), arch amd64
Revision: `feat/rfc0029-d1-platform-authz` at `eceab9dd`, review `2.6.0`;
**DR replica off** (working-tree patch, not committed), so 28 declared +
`flux-system` = 29 Kustomizations
Preconditions: compose gate for review `2.6.0` (`d14e06f`) passed the same
morning, A1–A14, A16–A23, B1–B10, C0–C22 · scope is the rows this change
touches, listed below; K4/K5 ran only through `make e2e`

| Group | Result | Evidence |
|---|---|---|
| K1 bring-up | PASS | `make up` exit 0; **29/29 Ready**; `kind-seed.sh` 8/8 |
| K2 delivery | PASS | review pod on `review-service:2.6.0`; 7/7 ResourceSets Ready |
| K3 admission/secrets | PASS, after finding 1 | 42/42 ExternalSecrets synced (incl. `platform-db-db-authz-secret`); db-isolation **99/99** (`db_authz` allowed only `postgres` and `review`); K3.7 **5/5**; K3.8–K3.9 **12/12**; K3.10 Job and first CronJob run Complete, `authz applied: roles [review] grants [review]` |
| K4/K5 via k6 | PASS, after finding 2 | saga 4/4 (9/9), smoke 16/16 (55/55), staff 5/5 (59/59), operator 1/1 (26/26) |
| Drift drill | PASS | four in-reach drifts repaired by one run, guards 1 → 0 within a minute each way, three alerts pending; a `postgres`-granted membership failed the run and the next scheduled one, `KubeJobFailed` firing after 5 min, recovered after a manual revoke ([evidence](../audits/database-authorization-evidence.md#kind-fresh-bring-up)) |

Findings:

1. **K3.8 failed on the first bring-up.** review's migrate created
   `schema_migrations` four seconds after a CronJob run, so the owner's default
   privileges left it with `INSERT`/`DELETE` for `review_runtime` until the next
   run. Fixed in the same PR: the Job creates the table as the owner before any
   migrate. The second bring-up passed.
2. **K3.7 counted instances, not object types.** The `pg_default_privileges`
   query runs on all three instances, so the row saw 9 series for `review`
   where it wanted 3; every series was `0`. `smoke.js` now collapses instances
   first.

### 2026-09-29: the Kubernetes 1.35.8 baseline (RFC-0032 Phase 1)

Cluster: kind `homelab`, 4 nodes,
`kindest/node:v1.35.8@sha256:07b2536e30b803ed61d1677a79df6115f798ce64c80f9e22f6ed45afd09323c0`
(every node's image ID equals it), recreated for this run; Kind CLI v0.33.0
Host: Linux + Docker (cgroup v2, `/var/lib/docker` on ZFS), arch amd64;
containerd 2.3.4 in the nodes
Revision: `chore/rfc-0032-kind-136` on `main` at #1118 — the pins unchanged
from the 2026-09-25 run
Preconditions: no service code changed (a platform-version run, not a release),
so no compose gate applies · no prior cluster

| Group | Result | Evidence |
|---|---|---|
| K0 machine | PASS | tools present; 21/21 route hostnames resolve; `homelab-ca` (valid to 2036-09-26) trusted in NSS |
| K1 bring-up | PASS | `make up` 1m36s exit 0; **29 declared + `flux-system` = 30/30 Ready**, no force-sync needed; `kind-seed.sh` 8/8; WorkerDeployments Current = Target (`2.9.0-7869`, `0.12.0-7d47`) |
| K2 delivery | PASS | 10/10 service pins + frontend `3.2.1`, admin-service `0.4.1`, mockpay and checkout-worker coupled; 7/7 ResourceSets and every HelmRelease Ready; `auth` absent |
| K3 admission/secrets | PASS, with finding 1 | Kyverno 3.9.1 / v1.19.1: 6 ClusterPolicies Ready (1 Enforce), 1 cleanup policy, 2 exceptions (expire 2026-12-31), **0 policy failures**, default-namespace pod rejected; OpenBAO 3/3 unsealed (`awskms`, plugin); 38/38 ExternalSecrets synced; db-isolation **72/72**; edge sweep (manifest) PASS; **kindnet enforces NetworkPolicy** (K3.5 probes) |
| K4 edge/identity | PASS, with finding 2 | 35/35 HTTPRoutes and 33/33 policies Accepted, Gateway Programmed; k6 saga 4/4 (9/9), smoke 15/15 (50/50), staff 5/5 (59/59), operator 1/1 (26/26), rate limit RL.1/RL.2; browser: storefront sign-in as `alice` over the real edge (15 products, 4 notifications), backoffice sign-in as `duyne` through `duynhlab-staff` (7 nav items, cards rendered, catalog rows) |
| K5 signals | PASS | smoke telemetry rows green; 78/78 scrape targets up; firing: `Watchdog`, the count-once `CheckoutAvailabilityUnknownSKU` from A21, and three `ticket` slow-burn alerts from the gate's deliberate errors (1h SLI ratio back to 0) — expected, see K5.8 |
| Platform version | PASS | `ImageVolume` beta **enabled** and `KubeletPSI` on; 6 `container_pressure_*` families × 374 series observed, not adopted; `StrictIPCIDRValidation` is alpha and off on 1.35; deprecated-API requests are Kyverno's own legacy types, the Temporal Worker Controller's only (deprecated) `v1alpha1`, and `endpoints/v1` — none removed in any release. A follow-up apiserver audit named the Endpoints clients: vmagent (converted ServiceMonitors rendered `role: endpoints`) and Pyroscope's metastore client (`kubernetes:///`), both moved off it; only the control plane reads Endpoints now, which keeps `apiserver_requested_deprecated_apis{resource="endpoints"}` at 1 |
| K6 wrap | PASS | `make down` removes cluster and registry |

**Findings:**

1. **The app namespaces lose `deny-all-ingress` once `apps-local` applies.**
   `namespaces.yaml` gives them `platform.duynhlab.dev/tier: app`; the five
   domain ResourceSets then apply the same Namespaces from a template without
   that label, flux-operator takes the objects over, the label is gone, and
   Kyverno's `synchronize: true` deletes the generated NetworkPolicy. Only
   `platform` and `identity` keep one. Independent of the Kubernetes version;
   filed as its own change.
2. **The Backoffice renders a blank page on a reload with a live staff session**
   (`#root` empty, no JS error, no failed request, still blank after 12 s),
   while a fresh load and client-side navigation work. **Resolved.** It was
   reproduced in a headed Chrome, and the cause was the edge, not
   `admin-service`: the HTTPRoute set `X-Frame-Options: DENY`, which refused
   keycloak-js's same-origin `/silent-check-sso.html` iframe, so `init()` never
   settled. The route now sends `SAMEORIGIN` + `frame-ancestors 'self'`, and K4.7
   gains the reload step.
3. **This runbook's K3.5 claimed kindnet does not enforce NetworkPolicy**, and K2.3's
   checkout-worker command read a field the WorkerDeployment no longer has. Both
   corrected in this run.

**Decision: ELIGIBLE** for the 1.35.8 baseline.

### 2026-09-25: train #2 and the RFC-0031 final gate

Cluster: kind `homelab`, 4 nodes, `kindest/node:v1.34.3`, recreated for this run
(the previous cluster was deleted to fit the compose gate's build)
Host: Linux + Docker, arch amd64
Revision: `main` at #1097 + #1098 — pins asserted: `user 2.4.0` · `product 1.15.0`
· `inventory 0.8.0` · `cart 2.3.0` · `order 2.9.0` (API + worker) · `review 2.3.0`
· `shipping 1.8.0` · `notification 2.3.0` · `payment 2.5.0` (API + mockpay) ·
`checkout 0.12.0` (API + abandonment worker)
Preconditions: compose gate (A/B/C + C22) passed 2026-09-25 on the same
candidates (#1095) · tags pinned on `main` · no prior cluster

| Group | Result | Evidence |
|---|---|---|
| K0 machine | PASS | 4/4 nodes Ready; the new `homelab-ca` (valid to 2036-09-22) replaced the old one in NSS and in the CLI bundle; Grafana 200 and Keycloak 302 **without `-k`** |
| K1 bring-up | PASS | `make up` exit 0; **30/30 Kustomizations Ready** after the RustFS bucket Job was unblocked (finding 1); `kind-seed.sh` 8/8; WorkerDeployments Current = Target (`2.9.0-7869`, `0.12.0-7d47`), the `2.8.1` version draining its pinned runs |
| K2 delivery | PASS (after #1098) | image↔pin 13/13 once the order worker pin landed — the first table showed it on `2.8.1` (finding 2) |
| K3 admission/secrets | PASS | 6/6 ClusterPolicies, **0 policy failures**; 38/38 ExternalSecrets `SecretSynced`; OpenBAO unsealed (awskms via floci); 3 CNPG clusters at 3/3 |
| K4 edge/identity + K5 signals | PASS | k6 `GATE=kind`: smoke 15/15 (50/50), saga 4/4 (9/9), staff 5/5 (59/59), operator 1/1 (26/26). Smoke needed two re-runs, both for known reasons: K5.2/K5.5 before the first traffic had produced every service's span and the SDK series, K5.8 while A21's count-once `CheckoutAvailabilityUnknownSKU` was still inside its 15 m window |
| Train #2 in ClickHouse | PASS | `exception.message` on the fleet's error records; the only `error.message` rows came from the `2.8.1` worker before #1098; `process.started` from all 13 identities; 10 catalog names observed; deny keys (`client.address`, `user_agent.original`, `user.id`, `to`, `origin`) on app spans **0** (control `http.route` 71); `k8s.pod.name` on 87/87 app log records |
| Profiles | PASS | Pyroscope `service_name` 13 identities + the two platform agents; `service_namespace`, `deployment_environment`, `service_version` non-empty on all — which is how finding 3 surfaced |

**Findings:**

1. **`quay.io/minio/mc` answers `401` to anonymous pulls.** The RustFS bucket
   Job and its CronJob sat in `ImagePullBackOff`, holding `storage-local` and
   everything behind it (12 waves). Unblocked here by loading the same
   `RELEASE.2025-08-13T08-35-41Z` build from the host into the nodes. Fixed
   afterwards by moving both to the AWS CLI on `public.ecr.aws`.
2. **#1097 missed the order worker pin** (`kubernetes/apps/order-worker.yaml`
   still named `2.8.1`); fixed in #1098.
3. **mockpay's `service.version` was hard-coded to `2.4.3`** in its
   `OTEL_RESOURCE_ATTRIBUTES`, so its profiles and spans carried a version the
   pod was not running; corrected to `2.5.0` with the RFC-0031 closing PR.

**Decision: ELIGIBLE**

### 2026-09-24: the slogx fleet release (RFC-0031 Phase 3)

Cluster: kind `homelab`, 4 nodes, `kindest/node:v1.34.3`
Host: Linux + Docker, arch amd64
Revision: `feat/rfc-0031-fleet-train` (#1088) — pins asserted: `user 2.3.0` ·
`product 1.14.0` · `inventory 0.7.0` · `cart 2.2.0` · `order 2.8.0` (API +
worker) · `review 2.2.0` · `shipping 1.7.0` · `notification 2.2.0` ·
`payment 2.4.0` (API + mockpay) · `checkout 0.11.0` (API + abandonment worker)
Preconditions: compose train gate (A/B/C + privacy + events) passed 2026-09-24
on the same candidates · tags pinned in this branch · no prior cluster

| Group | Result | Evidence |
|---|---|---|
| K0 machine | PASS | 4/4 nodes Ready; the new `homelab-ca` replaced the old one in NSS and in the CLI bundle — Grafana, the gateway and Keycloak answer 200 **without `-k`** |
| K1 bring-up | PASS | **30/30 Kustomizations Ready**; `kind-seed.sh` 8/8; both WorkerDeployments at Current = Target (`2.8.0-54b4`, `0.11.0-d98b`) |
| K2 delivery | PASS | image↔pin **13/13 exact** |
| K3 admission/secrets | PASS | 6/6 ClusterPolicies, **0 policy failures**; 38/38 ExternalSecrets synced; OpenBAO unsealed (awskms); 3 CNPG clusters at 3/3 |
| K4 edge/identity + K5 signals | PASS | k6 `GATE=kind`: saga 4/4 (9/9), smoke 15/15 (50/50), staff 5/5 (59/59), operator 1/1 (26/26) |
| No zap in any binary | PASS | `go version -m` on the binary in all ten release images: zero `go.uber.org/zap`, `otelzap`, `logger/zapx`, `zerolog`, `clog` lines. Control: `order-service:2.7.3` shows 4, so the scan does detect zap |
| Events in ClickHouse | PASS | `otel.otel_logs` grouped by `LogAttributes['event']`: `process.started` from all 13 identities (untraced, as designed — no request span at boot); `order.created`, `temporal.workflow.started`, `order.confirmed`, `order.manual_review.entered`, `order.compensation.completed`, `payment.authorization/capture/refund.completed`, `checkout.session.confirmed` — every request-scoped record carries a `TraceId` |
| Privacy on the cluster | PASS | 310 application records: none of `client_ip`, `user_agent`, `path`, `peer`, `user_id`, `email`, `phone`, `amount`, `duration`, `idempotency_key`; no email, demo username, Bearer or JWT in a body or value. (`user_agent`/`duration` do appear on `platform.envoy-gateway` — the edge access log, outside the application contract) |
| Propagation with tracing off | PASS | product's ResourceSet frozen, HelmRelease suspended, `TRACING_ENABLED=false`; a sampled `traceparent` to `/products/3/details` → the trace holds the edge spans, inventory's and review's server spans **parented on the edge egress span**, and no product span; product's two log records carry the same trace id and the egress span id. Reverted and resumed afterwards |

**Findings:**

- **The product list cache outlived the seed again** (K4.2 failed on the first
  smoke run, passed on the next). Same cause as the checkout 0.10.4 audit;
  still not a regression.
- **K5.8 failed once for the known ordering reason:** the staff gate ran
  before the re-run, so A21's `CheckoutAvailabilityUnknownSKU` (critical,
  count-once over 15m) was still firing. After it cleared at 06:31 UTC only
  ticket-severity alerts from the gate's deliberate errors remained, and
  smoke passed 50/50.
- **`make up` with a dedicated kubeconfig needs `TF_VAR_kubeconfig_path` too:**
  OpenTofu reads `var.kubeconfig_path`, not `KUBECONFIG`, so `flux-up` failed
  with `context "kind-homelab" does not exist` until it was set.

**Decision: ELIGIBLE**

### 2026-09-24: checkout 0.10.4 (confirm lock)

Cluster: kind `homelab`, 4 nodes, `kindest/node:v1.34.3`
Host: Linux + Docker, arch amd64
Revision: `fix/checkout-0.10.4` (#1087) — pins asserted: checkout API and the
abandonment worker at 0.10.4; every other pin unchanged from 2026-09-23
Preconditions: compose full audit (A/B/C) passed 2026-09-24 on the same
candidates · tags pinned in this branch · no prior cluster (`make up` created it)

| Group | Result | Evidence |
|---|---|---|
| K0 machine | PASS | 4/4 nodes Ready; `homelab-ca` trusted per user (NSS `certutil`, no sudo) and a CA bundle for CLI tools — `https://grafana.duynh.me` and the gateway answer 200 **without `-k`** |
| K1 bring-up | PASS | `make up` exit 0; **30/30 Kustomizations Ready**; `kind-seed.sh` 8/8 |
| K2 delivery | PASS | checkout `0.10.4` on both `checkout` and `checkout-abandon-0-10-4-7d97`; the other 13 images equal their pins |
| K3 admission/secrets | PASS | 6/6 ClusterPolicies, **0 policy failures**; 38/38 ExternalSecrets synced; OpenBAO unsealed (awskms via floci); 3 CNPG clusters at 3/3 |
| K4 edge/identity + K5 signals | PASS | k6 `GATE=kind`: saga 4/4 (9/9), smoke 15/15 (50/50), staff 5/5 (59/59), operator 1/1 (26/26) |
| Confirm lock (the change) | PASS | product scaled to 0 → confirm with key K1 = **503** → session reads `ready` → product back → confirm with a **different** key = **201**, order completed. On 0.10.3 this path answered 409 forever (finding of 2026-09-23) |

**Findings:**

- **The product list cache outlives the seed.** Right after `kind-seed.sh` the
  catalog list answered an empty array twice (03:07:33 and 03:08:42 UTC) and
  15 items from 03:09:47: the empty page cached before the seed stayed within
  its TTL, because the seed writes the database and nothing invalidates the
  list. It failed K4.2's non-empty assertion once. Not a regression; wait one
  cache TTL after seeding, or seed before anything reads the catalog.
- **The gate's own traffic trips alerts, in two ways.** A21 deliberately sends
  checkout an untracked SKU, which fires `CheckoutAvailabilityUnknownSKU`
  (critical, count-once over 15m) — so K5.8 must run before the staff gate, as
  `make e2e` orders it, or after the window. And the confirm-lock repro's 503s
  tripped checkout's page-severity burn alerts in a quiet hour; 1500 paced
  successful reads diluted the ratio and K5.8 passed at 50/50.
- **A fresh confirm right after product returns can still answer 503** while
  checkout's gRPC client reconnects; the next attempt succeeded. The session
  stayed `ready` throughout, which is the property this release fixes.

**Decision: ELIGIBLE**

Kept so the next audit inherits the findings instead of rediscovering them.

### 2026-09-23: the obsx v0.44.0 fleet release

Cluster: kind `homelab`, 4 nodes, `kindest/node:v1.34.3`
Host: Linux + Docker 29.1.3, arch amd64
Revision: `feat/fleet-images-obsx-v0-44` (#1084) — pins asserted: the ten service
tags plus both workers and mockpay, listed below
Preconditions: compose gate passed 2026-09-21 on the same ten candidates · tags
pinned in this branch · no prior cluster (`make up` created it)

| Group | Rows | Result | Evidence |
|---|---|---|---|
| K0 machine | 8 | PASS | kubectl/kind/flux/k6/helm/tofu/yq/jq/docker present; 4/4 nodes Ready; `gateway.duynh.me` and `id.duynh.me` resolve to 127.0.0.1 |
| K1 bring-up | 8 | PASS | `make up` exit 0 in 8m08s; **30/30 Kustomizations Ready**; `kind-seed.sh` 8/8; both WorkerDeployments report Current = Target on the new build ids |
| K2 delivery | 7 | PASS | image↔pin **13/13 exact** (table below); `auth` namespace absent; 7/7 ResourceSets Ready |
| K3 admission/secrets | 6 | PASS | 6 ClusterPolicies Ready, 2/2 PolicyExceptions live, **0 policy failures** across all reports; OpenBAO self-unsealed via floci; 38/38 ExternalSecrets `SecretSynced`; 3 CNPG clusters at 3/3 instances |
| K4 edge/identity | 10 | PASS | k6 smoke K4.1–K4.8 15/15 rows; 301→200 at the edge; both realms mint tokens; customer token refused at the edge on `/protected/` |
| K5 signals | 10 | PASS | k6 K5.2–K5.9 all green; traces rooted at the edge across 14 services; Pyroscope and ClickHouse checks below |
| K6 wrap | 3 | — | teardown pending owner sign-off on #1084 |

**k6 gate, `GATE=kind`: 25 rows, 144/144 assertions.**

    saga      SG.1 SG.2 SG.3 SG.4          4/4 rows    9/9 assertions
    smoke     K4.* K5.*                   15/15 rows  50/50 assertions
    staff     A17 A18 A19 A21 A22          5/5 rows   59/59 assertions
    operator  A20                          1/1 rows   26/26 assertions

**Image ↔ pin comparison (K2.2):**

    user          pinned 2.2.4    running 2.2.4    ✓
    product       pinned 1.13.4   running 1.13.4   ✓
    inventory     pinned 0.6.3    running 0.6.3    ✓
    cart          pinned 2.1.4    running 2.1.4    ✓
    order         pinned 2.7.3    running 2.7.3    ✓
    review        pinned 2.1.4    running 2.1.4    ✓
    shipping      pinned 1.6.4    running 1.6.4    ✓
    notification  pinned 2.1.4    running 2.1.4    ✓
    payment       pinned 2.3.4    running 2.3.4    ✓
    checkout      pinned 0.10.3   running 0.10.3   ✓
    order-worker  pinned 2.7.3    running 2.7.3    ✓  (Current build 2.7.3-9648)
    checkout-wkr  pinned 0.10.3   running 0.10.3   ✓  (Current build 0.10.3-669b)
    mockpay       pinned 2.3.4    running 2.3.4    ✓

**RFC-0031 Phase 1 checkpoint — the four claims, read off the running cluster:**

*Profile identity (ADR-074, Task 1.4).* Pyroscope now answers on all four
labels; the two the ADR measured **empty** carry values:

    service_name            14 values (10 services + 2 workers + alloy + pyroscope)
    service_namespace       10 values
    deployment_environment   1 value  — production      <- was empty
    service_version         10 values — 2.2.4, 1.13.4, 0.6.3, …  <- was empty

*Resource identity on traces (Task 1.2).* Every application span carries
`service.version`, `deployment.environment.name` and `service.namespace`, and
the versions equal the deployed tags — which is also how the mockpay finding
below was caught.

*Seconds-histogram View (ADR-073 as amended, Task 1.3).* The fleet boundary set
reaches instruments a name-matching View never did and a `forbidigo` rule could
never have seen, because the Temporal SDK builds them inside a library:

    http_server_request_duration_seconds          13 boundaries + Inf  ✓
    rpc_server_call_duration_seconds              13 boundaries + Inf  ✓
    temporal_activity_execution_latency_seconds   13 boundaries + Inf  ✓
    temporal_workflow_endtoend_latency_seconds    13 boundaries + Inf  ✓
    db_client_operation_duration_seconds           9 boundaries + Inf  (its own named View, by design)

*Error semantics (Task 1.5).* Covered by the k6 rows and the pkg unit tests; no
separate cluster assertion was added.

**Findings:**

- **mockpay carried its version twice and the second copy was stale** — the
  image tag moved to 2.3.4 while `service.version` inside
  `OTEL_RESOURCE_ATTRIBUTES` stayed at 2.3.1, so a pod running 2.3.4 reported
  2.3.1 on every span. Fixed in this PR. Found by reading the resource attribute
  off a live span rather than trusting the manifest.
- **The `$imagepolicy` markers describe automation that is not installed.** No
  `ImageRepository`, `ImagePolicy` or `ImageUpdateAutomation` exists anywhere
  under `kubernetes/`; the tags are literals. That is why these pins had drifted
  three releases behind. Recorded in this PR's commit; the choice between
  removing the markers and installing the controller is the owner's.
- **A failed confirm leaves a checkout session permanently unconfirmable.** With
  the catalog unseeded, confirm answered 503 fail-closed — correct — but the
  in-flight claim it left behind made every later confirm answer 409 "a confirm
  is already in flight", including after the underlying cause was gone.
  `POST /sessions` returns the same open session, so a client cannot escape it;
  only `DELETE` clears it. Not a regression from this release, and not filed as
  a fix here.
- **The audit's own failed runs tripped the SLO burn alerts.** Running the gate
  before seeding produced 503s and 409s that fired
  `CheckoutHighOverallErrorRate` at `page`. The alerts were right; K5.8 passed
  once clean traffic brought `slo:sli_error:ratio_rate1h` back to 0.00125
  against a 0.144 threshold. Worth knowing for the next audit: **seed first**.

**Decision: ELIGIBLE**

Rows not run — outstanding, not passed:

- **K5, propagation with `TRACING_ENABLED=false`** (RFC-0031 Phase 1 checkpoint).
  Holding that env against Flux needs a Kustomization suspended for the length
  of the test, which is a bigger intervention than the row is worth on an
  audited cluster. The behaviour is covered by the obsx unit test that asserts
  the W3C propagator is installed before any signal branch.
- **K6.3 teardown.** The cluster is left up until #1084 is merged.

---

### 2026-08-17: the first run

The first time the Envoy/Keycloak layer ever reconciled on Kind.
**BLOCKED at first run, ELIGIBLE after six fixes**, each re-proved on a cluster
rebuilt from zero. 23/23 Kustomizations Ready, `make up` in 2m56s, image↔pin
table 15/15 exact, 7/7 ResourceSets Ready, OpenBAO self-unsealed 3/3, 0
ExternalSecrets unsynced.

**Eight defects, all fixed:**

| PR | Defect |
|---|---|
| #791 | CRD delivery impossible via Helm; edge unreachable from the host |
| #792 | 13/13 `BackendTrafficPolicy` invalid → 500 on the entire API |
| #793 | OpenBAO bootstrap hangs on a standby node → the whole Flux chain wedges |
| #794 | `keycloak-token.sh` cannot reach an HTTPS Keycloak, **and its failure reads as a passing test**; worker telemetry identity settled |
| #795 | PSS `restricted` unsatisfiable → disabled with conditions recorded; PgDog had no probes |
| #796 | ADR-038 pins split out of the audit branch |

Plus ten documentation-drift items. The settled question is
[K5.4](#k5-the-four-signals): **there is no telemetry identity collision on the
cluster.**

**Rows it could not run:** K4.6, K4.7, K5.1, K5.3, K5.7 and part of K5.5 — all
for want of seeded data and a browser. [K1.6](#k1-bring-up) and the
agent-browser skill close that gap; those rows are first-class above.

### 2026-08-25: the first complete pass

**ELIGIBLE.** The first run in which every K-row was actually executed. A cluster
built from zero on macOS + podman reported **23/23 Kustomizations Ready**, 101
pods Running, `kind-seed.sh` 8/8, 13 first-party images matching their pins line
by line, 41/41 HelmReleases Ready, and `make tf-plan` a zero diff. The compose
A/B/C audit ran first on the same pinned tags, as the preconditions require.

**Three rows ran for the first time in this repo's history:**

1. **K4.6 / K4.7.** The 2026-08-17 run recorded them as "could not run". They were
   blocked on a step no document carried: on macOS the edge's `homelab-ca`
   certificate must be trusted in the **System** keychain. The login keychain is
   not enough — `curl` accepts it and Chrome still answers
   `net::ERR_CERT_AUTHORITY_INVALID`, because Chrome reads root trust from the
   System store only. Three Chrome flag workarounds were measured and all fail:
   `--ignore-certificate-errors`, `--ignore-certificate-errors-spki-list` (leaf
   *and* CA SPKI), and a dedicated `--profile`. The working step is now in
   [K4.6](#k4-the-real-edge-and-identity) and in
   [`cert-manager-setup.md`](https://knowledge-base.duyne.workers.dev/docs/networking/cert-manager-setup/#verify).
2. **The ADR-045 rate-limit row.** `make e2e-ratelimit GATE=kind` drove under and
   over the ceiling and returned 429 with draft-03 `X-RateLimit-*` headers. That
   ADR's own 2026-08-22 amendment admits the row "was never exercised" — it is a
   separate `make` target from `make e2e`, which is how it stayed unrun.
3. **SG.4.** Behavior `Pinned`, deployment `order/order-fulfillment`, ran on the
   Current build id `2.5.0-498f`, no half-finished ramp — ADR-054's proof, and
   something compose structurally cannot give.

**Outcome:** nine ADRs (041, 042, 043, 044, 045, 048, 049, 050, 053) moved to
`Adoption: Complete`, and RFC-0023 and RFC-0024 to `implemented`.

**Five findings, all fixed in the same PR:**

| # | Finding |
|---|---|
| 1 | **`make e2e` ran its targets in the wrong order**, and it fails on *both* gates. `e2e-smoke` came before `e2e-saga`, but smoke's C6/K5.2 asserts all ten services have spans and `checkout`/`payment` only emit once the saga drives the funnel. Both runbooks mandate a from-scratch stack, so the first `make e2e` always failed that row. Reordered. |
| 2 | **Compose C13 could only fail.** It queried the Vector leg `_stream:{service="gateway"}`, which holds **0** lines; ADR-060 (#886) moved the edge access log to OTLP — 1540 lines under `service.name="platform.envoy-gateway"`, same field set. Re-pointed. |
| 3 | **Compose A15 has never been runnable.** `compose.yaml` sets neither `TEMPORAL_DEPLOYMENT_NAME` nor a build id and `git log -S` shows it never has. The runbook called it "the only place the ENV CONTRACT can be gated before Kind"; it is not, and the proof lives at K1.7 + SG.4. Marked. |
| 4 | **`AGENTS.md`'s Kustomization count was stale** — it said a cluster reports 24. With `mcp-local` commented out since 2026-08-21 it reports **23**. Corrected, with a note to count at run time. |
| 5 | **K4.6/K4.7's keychain blocker** (above) was undocumented in both this runbook and `cert-manager.md`. Documented, including the three workarounds that do not work. |

**One row deliberately not run:** [K6.3](#k6-evidence-and-teardown) `make down`.
The owner kept the cluster up to explore it. Nothing else was skipped.

### 2026-08-20: the arm64 bring-up

The first bring-up on macOS + podman on Apple silicon, and the run that found the
largest defect the Compose gate is structurally unable to see.

**Headline finding: the whole fleet published amd64-only images.** On an arm64
Kind cluster **not one first-party pod could start**. Compose builds from a
working copy for the host's own architecture and never consults a published
manifest list, so every Compose run had been green throughout — which is why
[K0.7](#k0-the-machine) now exists as a preflight row rather than something the
auditor discovers at K1.

**Fixed at the root, and verified — not inferred.** `duynhlab/gha-workflows`
**PR #114** (`566b6222`) made multi-arch the default; twelve service PRs added the
Dockerfile cross-compile; twelve tags were cut and each one was then fetched from
the GHCR manifest API and confirmed to be a real index carrying **both**
`linux/amd64` and `linux/arm64`:

| Tag | Tag | Tag |
|---|---|---|
| `product` 1.13.1 | `order` 2.3.1 | `cart` 2.1.1 |
| `checkout` 0.9.1 | `notification` 2.1.1 | `payment` 2.3.1 |
| `review` 2.1.1 | `shipping` 1.6.1 | `user` 2.2.1 |
| `inventory` **0.6.0** | `frontend` 3.2.1 | `admin-service` 0.4.1 |

`inventory` took a **minor**, not a patch, because its `main` carried four
unreleased commits. `mockpay` → 2.3.1 and `checkout-worker` → 0.9.1 followed by
their pair rules ([K2.3](#k2-gitops-delivered-what-the-manifests-promise)).
homelab **#837** re-pinned all of it (`make validate` green;
`validate_worker_build_id` still reports builds `[1.13.2]` consistent), and
homelab **#836** added `scripts/kind-seed.sh` ([K1.6](#k1-bring-up)).

**One residual gap at the time** — `order-service:1.13.2` — plus two honest CI
gaps. *(The first was closed on 2026-08-21: the worker moved to build `2.4.0`,
which carries both platforms. Kept here because the reasoning is the part worth
re-reading, not the status.)*

1. **`order-service:1.13.2` has no arm64 leg and cannot get one in place.** The
   frozen Worker Versioning build id is enforced by `validate_worker_build_id`
   ([K2.3](#k2-gitops-delivered-what-the-manifests-promise)): force-pushing the
   tag would change the code behind a determinism-frozen build id, and a new tag
   is a full worker version cutover (replay corpus + activation + drain), not a
   pin bump. On an arm64 cluster the order saga therefore has **no poller**. Two
   ways out were open at the time: **backfill** a `linux/arm64` leg onto the
   existing tag while preserving the amd64 digest, or **cut a new build id** under
   RFC-0021's activation procedure. The second was taken on 2026-08-21 — the
   worker is `2.4.0` and carries both platforms — which is why
   [K0.8](#k0-the-machine) now asserts arm64 coverage instead of excusing its
   absence.
2. **The pre-push Trivy gate builds single-platform** — `load: true` cannot take a
   multi-platform build result — so the **arm64 layers ship unscanned**. A
   vulnerability present only in the arm64 base or toolchain passes the gate.
3. **`docker-sign.yml` signs only the index digest**, not the per-arch children.
   `cosign verify <tag>` still passes, so this is not load-bearing today: Kyverno
   `verifyImages` is only an RBAC comment and Flux's OCI cosign verify is
   commented out. It becomes load-bearing the moment either is switched on.

**A gate that failed silently in the "wrong" repo.** `inventory-service` was the
only live service still on the old `.golangci.yml` — the other nine share one
byte-identical curated config. That drift had failed its Check gate since
golangci-lint v2.12.2, and because `docker-build` needs `go-check`, the repo could
publish **no image at all**; four commits were merged over the red gate before
anyone noticed. Fixed in inventory-service **#57** — which unblocked publishing
but is *not* why that tag took a minor: the behaviour changes in the four already
merged commits are. The lesson for this runbook:
a Kind bring-up surfaces a *publishing* failure in a service repo as a pull
error here, so read [K2.2](#k2-gitops-delivered-what-the-manifests-promise)'s
failures as possibly-upstream before assuming a pin is wrong.

Also from this run: the two podman sysctls now in
[`setup.md` § Before you start](https://knowledge-base.duyne.workers.dev/docs/platform/setup/#before-you-start), both found by hitting them
([K0.1](#k0-the-machine)).

---

## References

- [Compose E2E release audit](../../local-stack/docs/e2e-audit.md) — the twin gate
- [Setup guide](https://knowledge-base.duyne.workers.dev/docs/platform/setup/) — bring-up commands, podman prerequisites
- [E2E fixtures](../../local-stack/docs/e2e-seed-data.md) in the test repository
- [Flux waves](https://knowledge-base.duyne.workers.dev/docs/platform/flux-waves/) — the full Flux graph
- [Platform hub](https://knowledge-base.duyne.workers.dev/docs/platform/) — deployed vs planned, doc map
- [Application delivery](https://knowledge-base.duyne.workers.dev/docs/platform/application-delivery/) — ResourceSets, image pins, domain labels
- [Envoy Gateway](https://knowledge-base.duyne.workers.dev/docs/networking/envoy-gateway/) — the edge resource model and failure modes
- [MCP servers](https://knowledge-base.duyne.workers.dev/docs/ai/mcp-servers/) — the four servers (off since 2026-08-21), access model, the Grafana token
- [Alert catalog](https://knowledge-base.duyne.workers.dev/docs/observability/alerting/alert-catalog/) — including the rows inactive on Kind
- [ClickHouse](https://knowledge-base.duyne.workers.dev/docs/databases/clickhouse/) — the engine board, and the tuning deferred to this gate
- [Policy catalog](https://knowledge-base.duyne.workers.dev/docs/security/policy-catalog/) · [Policy exceptions](https://knowledge-base.duyne.workers.dev/docs/security/policy-exceptions/)
- [Network policies](https://knowledge-base.duyne.workers.dev/docs/networking/network-policies/) — what the isolation sweeps assert
- [OpenBAO runbooks](https://knowledge-base.duyne.workers.dev/docs/security/openbao-deployment/#operational-runbooks) — what to do when a secret is missing
