# Messaging architecture diagrams

RFC-0035 research views of an application event bus on Apache Kafka. Nothing
here is deployed. In the two topologies, every component and path the design
adds is dashed and labelled **reference**; solid boxes are what exists today. In
the three sequence views, every **message** belongs to the research design;
the participant boxes are dashed and labelled **reference** when the component
or table is new, and solid when it runs today. Explained in
[RFC-0035 research § Candidate design](../../proposals/rfc/RFC-0035/research.md#candidate-design-from-the-owners-answers).

[Architecture index](../README.md)

## Phase 1: Kafka on local-stack

What compose would add for the first problem, and which service writes or reads
each topic.

<p align="center"><a href="rfc0035-local-stack.svg"><img src="rfc0035-local-stack.svg" alt="local-stack phase: producers, three Kafka nodes and their topics, consumers, one Postgres container" width="960"></a></p>
<p align="center"><sub>Source <a href="rfc0035-local-stack.drawio"><code>rfc0035-local-stack.drawio</code></a> · <a href="img/rfc0035-local-stack.png">PNG</a></sub></p>

## Phase 2: Kafka on Kind

Where Strimzi, the Kafka cluster and its Git-declared topics and users would sit
on Kind, and which open Kind-phase question each part carries.

<p align="center"><a href="rfc0035-kind.svg"><img src="rfc0035-kind.svg" alt="Kind phase: Flux, cert-manager, vmagent, KEDA, KafkaTopic and KafkaUser, Strimzi operators, Kafka cluster, Kafka Exporter and three services" width="960"></a></p>
<p align="center"><sub>Source <a href="rfc0035-kind.drawio"><code>rfc0035-kind.drawio</code></a> · <a href="img/rfc0035-kind.png">PNG</a></sub></p>

## Order confirmed to notifications, end to end

The confirm pivot's `order.confirmed` event becomes the two customer
notifications, through the outbox, Kafka and a consumer group (sequence view).

<p align="center"><a href="rfc0035-order-confirmed.svg"><img src="rfc0035-order-confirmed.svg" alt="Sequence from the ConfirmOrder transaction through the order relay and Kafka to the notification inbox rows" width="960"></a></p>
<p align="center"><sub>Source <a href="rfc0035-order-confirmed.drawio"><code>rfc0035-order-confirmed.drawio</code></a> · <a href="img/rfc0035-order-confirmed.png">PNG</a></sub></p>

## An ordered event topic when a handler fails

In-place retry, the one-transaction failure transition, per-key blocking and
replay (sequence view).

<p align="center"><a href="rfc0035-ordered-failure.svg"><img src="rfc0035-ordered-failure.svg" alt="Sequence of a dead-lettered event, a blocked key, a parked event and a replay" width="960"></a></p>
<p align="center"><sub>Source <a href="rfc0035-ordered-failure.drawio"><code>rfc0035-ordered-failure.drawio</code></a> · <a href="img/rfc0035-ordered-failure.png">PNG</a></sub></p>

## A command topic when a handler fails

Tiered retry topics and the dead-letter topic on an unordered command topic,
each hop acknowledged before its offset is committed (sequence view).

<p align="center"><a href="rfc0035-command-retry.svg"><img src="rfc0035-command-retry.svg" alt="Sequence of a command moving through two retry topics to the dead-letter topic" width="960"></a></p>
<p align="center"><sub>Source <a href="rfc0035-command-retry.drawio"><code>rfc0035-command-retry.drawio</code></a> · <a href="img/rfc0035-command-retry.png">PNG</a></sub></p>
