---
type: diagrams
summary: "Diagrams trace how workloads receive secrets, certificates and trust material."
---

# Secrets architecture diagrams

How secrets, certificates and trust reach the workloads that use them.

[Architecture index](../README.md)

## Secrets, TLS and trust pipeline

OpenBao (floci auto-unseal, bootstrap Job) → ESO → Kubernetes Secrets →
consumers; database runtime-password rotation; database TLS, edge certificate
and CA bundle. Explained in
[`secrets/README.md` § Platform pipeline](../../secrets/README.md#platform-pipeline).

[![OpenBao through External Secrets to Kubernetes Secrets and their consumers, with rotation and TLS](pipeline.svg)](pipeline.svg)
Source: [`pipeline.drawio`](pipeline.drawio) · [PNG](img/pipeline.png)
