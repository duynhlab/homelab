# Audits

Dated evidence of what was checked on this platform and what was found. An audit
describes its own date and commit. For how a component works today, read
[the docs site](https://knowledge-base.duyne.workers.dev/docs/).

| Date | Audit | What it covers |
|---|---|---|
| 2026-09-10 | [ClickHouse on Kind](2026-09-10-clickhouse-kind.md) | Rollout, merge, TTL and cold-tier drills, and alert expressions |
| 2026-09-16 | [Telemetry standards](2026-09-16-telemetry-standards.md) | Service code and configuration against the telemetry standards |
| 2026-10-23 | [Telemetry implementation](2026-10-23-telemetry-implementation.md) | Telemetry code, configuration and tests, with the `F` findings |
| 2026-10-23 | [Telemetry documentation](2026-10-23-telemetry-documentation.md) | The telemetry pages against the application contracts |
| 2026-10-23 | [Analytics telemetry](2026-10-23-analytics-telemetry.md) | The RFC-0030 source review |
| several | [Database authorization evidence](database-authorization-evidence.md) | The runtime test, the Kind bring-ups and the drift drills of the role split |
| several | [Database platform review](database-platform-review.md) | Findings on the database pages and the infrastructure follow-ups |

## Evidence rules

- Record the source SHA, runtime versions, start/end time, and architecture.
- Separate manifest facts from live observations.
- Record every replica when the claim is replica-sensitive.
- Use `inconclusive` when a bounded observation window expires.
- Do not promote query compatibility to alert-firing evidence.
- Never record passwords, DSNs, Secret values, or complete environment dumps.
