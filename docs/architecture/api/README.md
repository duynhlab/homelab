# API architecture diagrams

How the platform's APIs connect: the SPAs, the gateway and the services behind
it.

[Architecture index](../README.md)

## Platform API topology

The SPAs' routes through the gateway, every documented gRPC method between
services, the order worker's activities and the payment ↔ mockpay loop.
Explained in
[`api/api.md` § Platform API Topology](../../api/api.md#platform-api-topology).

<p align="center"><a href="platform-api.svg"><img src="platform-api.svg" alt="Platform API topology: SPAs through Envoy Gateway to the services, their gRPC calls and the order worker" width="960"></a></p>
<p align="center"><sub>Source <a href="platform-api.drawio"><code>platform-api.drawio</code></a> · <a href="img/platform-api.png">PNG</a></sub></p>

## Product read on a cache miss

One public product read that misses Valkey and wins the stampede lock, told in
message order: the tiers it crosses and the five phases of the read. The first
sequence view drawn with the skill. Explained in
[`api/caching.md` § single product](../../api/caching.md#get-productv1publicproductsid--single-product).

<p align="center"><a href="product-cache-miss.svg"><img src="product-cache-miss.svg" alt="Sequence of a product read that misses Valkey and wins the stampede lock: browser, Envoy Gateway, product-service, Valkey, PgDog and product-db, in five phases" width="960"></a></p>
<p align="center"><sub>Source <a href="product-cache-miss.drawio"><code>product-cache-miss.drawio</code></a> · <a href="img/product-cache-miss.png">PNG</a></sub></p>
