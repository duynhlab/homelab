# Edge / identity

North-south failures at `*.duynh.me`: routing, policy, rate limits, upstream
health, JWT/JWKS, and the identity provider behind them.

## Authoritative docs

- Edge model: [networking/envoy-gateway](https://knowledge-base.duyne.workers.dev/docs/networking/envoy-gateway/);
  symptom tables: [networking/envoy-gateway-operations](https://knowledge-base.duyne.workers.dev/docs/networking/envoy-gateway-operations/#troubleshooting-by-symptom).
- Edge alerts: `docs/runbooks/envoy-gateway/`
  ([index](https://knowledge-base.duyne.workers.dev/docs/runbooks/envoy-gateway/)).
- Identity provider: [security/keycloak.md](https://knowledge-base.duyne.workers.dev/docs/security/keycloak/);
  Keycloak alerts: `docs/runbooks/keycloak/` (per-alert; no README yet).
- Verification contract (realms, edge vs in-service): [services/identity.md](https://knowledge-base.duyne.workers.dev/docs/services/identity/).

## Manifests

- `kubernetes/infra/configs/envoy-gateway/` (routes, SecurityPolicy, certificate).
- Edge cert is served by Envoy; issuance is cert-manager — see
  [secrets-tls](secrets-tls.md).

## Diagnose

| Symptom | First look |
|---|---|
| Mass 401 at the edge | JWKS reachability from the gateway; Keycloak up; realm/issuer config |
| 404 / wrong route | HTTPRoute merge, Host header must be a `*.duynh.me` name |
| 429 | rate-limit SecurityPolicy; local-first limiter (ADR-045) |
| 5xx / upstream unhealthy | upstream Service endpoints, pod health — then [applications](applications.md) |

```bash
make edge-isolation ARGS=--live   # edge NetworkPolicy allow-list sweep
```

Access from a host without the hosts file / 80-443 mapping: port-forward the
edge Service, keeping the `*.duynh.me` Host header — see
[platform/setup.md](https://knowledge-base.duyne.workers.dev/docs/platform/setup/#port-forward-instead-of-the-hosts-file).

## Boundary

- Current edge is **Envoy Gateway**. Kong is retired and survives only in decision records — ignore unless
  the request is about the migration.
- A firing `Edge*`/`EnvoyGateway*` alert goes to its runbook file; the symptom
  tables are for exploratory, alert-less investigation.
