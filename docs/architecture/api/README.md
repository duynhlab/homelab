---
type: diagrams
summary: "Diagrams trace browser requests through the gateway to backend services."
---

# API architecture diagrams

How the platform's APIs connect: the SPAs, the gateway and the services behind
it.

[Architecture index](../README.md)

## Platform API topology

The SPAs' routes through the gateway, every documented gRPC method between
services, the order worker's activities and the payment ↔ mockpay loop.
Explained in
[`api/api.md` § Platform API Topology](../../api/api.md#platform-api-topology).

[![Platform API topology: SPAs through Envoy Gateway to the services, their gRPC calls and the order worker](platform-api.svg)](platform-api.svg)
Source: [`platform-api.drawio`](platform-api.drawio) · [PNG](img/platform-api.png)

## Product read on a cache miss

One public product read that misses Valkey and wins the stampede lock, told in
message order: the tiers it crosses and the five phases of the read. The first
sequence view drawn with the skill. Explained in
[`api/caching.md` § single product](../../api/caching.md#get-productv1publicproductsid--single-product).

[![Sequence of a product read that misses Valkey and wins the stampede lock: browser, Envoy Gateway, product-service, Valkey, PgDog and product-db, in five phases](product-cache-miss.svg)](product-cache-miss.svg)
Source: [`product-cache-miss.drawio`](product-cache-miss.drawio) · [PNG](img/product-cache-miss.png)
