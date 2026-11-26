# MLOps and Deterministic Safety Gate for Particle Accelerators

A reference testbench illustrating how to deploy AI agents on critical control systems (EPICS) without risking hardware damage, running as microservices on **Red Hat OpenShift** with **Redis** and **Apache Kafka**.

---

## Architecture Overview

```
                         [ AI Agent / LLM ]
                                 │ (MCP / JSON-RPC)
                                 ▼
┌───────────────────── MCP Gateway (EPICS) ─────────────────────┐
│ 1. Rate limiting (Redis): max 5 setpoints / 60 s, fail-closed │
│ 2. Safety gate: setpoint bounded [30.0 A - 60.0 A],           │
│    out-of-bounds fallback 45.0 A                              │
│ 3. Audit: every decision published to Kafka                  │
└───────────────────────────────────────────────────────────────┘
          │                                      │
          ▼                                      ▼ topic: setpoint-audit
[ Simulated EPICS PVs ]                  ┌─────────────────────┐
                                         │  Apache Kafka 4.4   │
[ beam-producer ] ── beam-measurements ─▶│  (KRaft, PVC)       │
  simulated BPM, 1 msg/s                 └─────────────────────┘
                                                 │ beam-measurements
                                                 ▼
                                   [ drift-consumer (x2 replicas) ]
                                     Kolmogorov-Smirnov drift test
                                                 │
                                                 ▼ topic: drift-alerts
```

---

## Key Features

* **EPICS MCP Gateway:** Standardized tooling exposing read diagnostics and magnet setpoint controls.
* **Deterministic Safety Gate:** Enforces hardware boundaries at the software interface before reaching the machine.
* **Rate limiting with Redis:** Sliding-window limiter (sorted set) so an agent cannot flood the machine with setpoints; fail-closed if Redis is unavailable.
* **Event streaming with Kafka:** Beam measurements, drift alerts and a setpoint audit trail flow through Kafka topics (producers, consumer groups, partitions).
* **Statistical Data Drift:** Kolmogorov-Smirnov two-sample test, run continuously on the Kafka stream and periodically by a CronJob (p < 0.01 alert trigger).
* **Scientific FAIR Metadata:** `metadata_fair.jsonld` structured under Schema.org and QUDT ontologies for open-science reproducibility.
* **HPC-Ready CI/CD:** GitLab CI pipeline covering linting, test suites, and rootless Apptainer image building.

---

## Repository Layout

| File | Role |
|---|---|
| `mcp_epics_server.py` | MCP gateway: rate limit → safety gate → audit |
| `rate_limiter.py` | Redis sliding-window rate limiter |
| `audit.py` | Publishes each setpoint decision to `setpoint-audit` (best effort, never blocks) |
| `beam_producer.py` | Kafka producer simulating a Beam Position Monitor |
| `drift_consumer.py` | Kafka consumer: continuous drift detection → `drift-alerts` |
| `drift_monitoring.py` | Kolmogorov-Smirnov drift test (also run by the CronJob) |
| `rate_limit_demo.py` | Demo: an agent sends 8 setpoints, Redis lets 5 through |
| `redis.yaml`, `kafka.yaml` | OpenShift / Kubernetes manifests |
| `test_*.py` | Unit tests (fakeredis, fake Kafka producer: no broker needed) |

---

## Deployment on OpenShift

```bash
# Redis (password kept in a Secret, never in Git)
oc create secret generic redis-auth \
  --from-literal=REDIS_PASSWORD=<pwd> \
  --from-literal=REDIS_URL=redis://:<pwd>@redis:6379/0
oc apply -f redis.yaml

# Kafka 4.4 in KRaft mode (no ZooKeeper), persistent volume
oc apply -f kafka.yaml
oc exec deployment/kafka -- /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic beam-measurements --partitions 2
# same for drift-alerts and setpoint-audit (1 partition)

# Python services: Source-to-Image build from this repository
oc new-app python~https://github.com/bankchoukourath-ops/accelerator-beam-mlops-poc \
  --name=beam-producer -e APP_FILE=beam_producer.py -e PYTHONUNBUFFERED=1
# drift-consumer reuses the same image with APP_FILE=drift_consumer.py
oc scale deployment/drift-consumer --replicas=2

# Periodic drift check
oc create cronjob drift-check --schedule="*/5 * * * *" \
  --image=image-registry.openshift-image-registry.svc:5000/<project>/beam-producer:latest \
  -- python drift_monitoring.py
```

Operational notes learned on OpenShift:

* Containers run with a **random non-root UID**: Kafka logs are redirected to `/tmp` (`LOG_DIR`).
* KRaft needs a **stable `cluster.id`** across restarts.
* Kafka uses a **ReadWriteOnce PVC**, so the Deployment uses the **Recreate** strategy.
* Consumers in a group scale up to the **number of partitions**.
* Redis has readiness and liveness **TCP probes**.

---

## Quickstart (local)

1. **Clone the repository:**
```bash
git clone https://github.com/bankchoukourath-ops/accelerator-beam-mlops-poc.git
cd accelerator-beam-mlops-poc
```

2. **Install dependencies:**
```bash
pip install -r requirements.txt
```

3. **Run the test suite:**
```bash
pytest
```

---

## License
Distributed under the Apache 2.0 License. See `LICENSE` for details.
