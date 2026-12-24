---
type: diagrams
summary: "Diagrams show how Temporal workers receive tasks, scale and roll out a release."
---

# Workflow architecture diagrams

How Temporal work is started, served and scaled, and how one worker release
rolls out.

[Architecture index](../README.md)

## The Temporal work layer

Who starts each workflow, which queue and worker serve it, and which controllers
own each worker's builds and replicas. Explained in
[`api/workflows.md`](../../api/workflows.md).

[![Workflow starters, Temporal task queues, workers and the controllers that own their builds and replicas](temporal-keda.svg)](temporal-keda.svg)
Source: [`temporal-keda.drawio`](temporal-keda.drawio) · [PNG](img/temporal-keda.png)

## One worker release

The builds, the Progressive rollout and the per-build KEDA scaling while
order-fulfillment ramps from build A to build B. Explained in
[`api/workflows.md`](../../api/workflows.md) ·
[`api/temporal.md` § Worker Deployment Versioning](../../api/temporal.md#worker-deployment-versioning-as-built).

[![order-fulfillment worker builds A and B during a Progressive rollout with per-build KEDA scaling](temporal-worker-versions.svg)](temporal-worker-versions.svg)
Source: [`temporal-worker-versions.drawio`](temporal-worker-versions.drawio) · [PNG](img/temporal-worker-versions.png)
