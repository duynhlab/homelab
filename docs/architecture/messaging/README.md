# Messaging architecture diagrams

RFC-0035 research views of an application event bus on Apache Kafka. Nothing
here is deployed: every Kafka part is dashed and labelled `planned`, which at
the research stage means **reference, not deployed**. Explained in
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

## The receipt, end to end

One payment capture becomes one inbox row, through the outbox, Kafka and a
consumer group (sequence view).

<p align="center"><a href="rfc0035-receipt.svg"><img src="rfc0035-receipt.svg" alt="Sequence of the receipt from CapturePayment to the notification inbox row" width="960"></a></p>
<p align="center"><sub>Source <a href="rfc0035-receipt.drawio"><code>rfc0035-receipt.drawio</code></a> · <a href="img/rfc0035-receipt.png">PNG</a></sub></p>

## An ordered event topic when a handler fails

In-place retry, dead-lettering, per-key blocking and replay (sequence view).

<p align="center"><a href="rfc0035-ordered-failure.svg"><img src="rfc0035-ordered-failure.svg" alt="Sequence of a dead-lettered event, a blocked key, a parked event and a replay" width="960"></a></p>
<p align="center"><sub>Source <a href="rfc0035-ordered-failure.drawio"><code>rfc0035-ordered-failure.drawio</code></a> · <a href="img/rfc0035-ordered-failure.png">PNG</a></sub></p>

## A command topic when a handler fails

Tiered retry topics and the dead-letter topic on an unordered command topic
(sequence view).

<p align="center"><a href="rfc0035-command-retry.svg"><img src="rfc0035-command-retry.svg" alt="Sequence of a command moving through two retry topics to the dead-letter topic" width="960"></a></p>
<p align="center"><sub>Source <a href="rfc0035-command-retry.drawio"><code>rfc0035-command-retry.drawio</code></a> · <a href="img/rfc0035-command-retry.png">PNG</a></sub></p>
