# Task API – DevOps Project

A small REST API (Python / Flask, under 150 lines) for managing to-do tasks, used to practice DevOps end to end:
Git workflow, CI/CD, Docker, Kubernetes, observability (metrics, logs, traces) and security (SAST + DAST).

![CI/CD](https://github.com/<github-user>/task-api/actions/workflows/ci-cd.yml/badge.svg)

## Architecture

```
 developer ──push/PR──▶ GitHub ──▶ GitHub Actions
                                    ├─ test   : flake8 + pytest
                                    ├─ sast   : Bandit
                                    ├─ build  : docker build ─▶ DAST (OWASP ZAP) ─▶ push Docker Hub
                                    └─ deploy : kind cluster ─▶ kubectl apply ─▶ smoke test

 Docker Compose (local):  api:5000 ──metrics──▶ Prometheus:9090 ──▶ Grafana:3000
                                     └─traces (OTLP)──▶ Jaeger:16686
                          logs: JSON on stdout (docker logs / kubectl logs)
```

## API

| Method | Path            | Description               |
|--------|-----------------|---------------------------|
| GET    | `/health`       | Liveness / readiness      |
| GET    | `/metrics`      | Prometheus metrics        |
| GET    | `/tasks`        | List tasks                |
| POST   | `/tasks`        | Create `{"title": "..."}` |
| GET    | `/tasks/<id>`   | Get one task              |
| PUT    | `/tasks/<id>`   | Update `title` / `done`   |
| DELETE | `/tasks/<id>`   | Delete a task             |

Examples:

```bash
curl -X POST localhost:5000/tasks -H "Content-Type: application/json" -d '{"title":"Write Dockerfile"}'
curl localhost:5000/tasks
curl -X PUT localhost:5000/tasks/<id> -H "Content-Type: application/json" -d '{"done":true}'
curl -X DELETE localhost:5000/tasks/<id>
```

## Run locally (without Docker)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest -v                      # unit tests
flake8 app tests               # lint
bandit -r app                  # SAST
python -m app.main             # http://127.0.0.1:5000
```

## Run with Docker

```bash
docker build -t task-api .
docker run -p 5000:5000 task-api
```

Full stack with observability:

```bash
docker compose up -d --build
```

| Service    | URL                               |
|------------|-----------------------------------|
| API        | http://localhost:5000             |
| Prometheus | http://localhost:9090             |
| Grafana    | http://localhost:3000 (dashboard "API overview") |
| Jaeger     | http://localhost:16686 (service `task-api`) |

Logs: `docker compose logs -f api` (one JSON line per request, with `request_id` and `trace_id`).

## Deploy on Kubernetes (minikube)

```bash
minikube start
# use the image from Docker Hub: edit k8s/deployment.yaml -> image: <dockerhub-user>/task-api:latest
kubectl apply -f k8s/
kubectl rollout status deployment/task-api
minikube service task-api --url          # open the printed URL + /health
kubectl logs -l app=task-api -f
```

## CI/CD

`.github/workflows/ci-cd.yml` runs on every pull request and every push to `main`:

1. **test** – flake8 + pytest
2. **sast** – Bandit static scan (report uploaded as artifact, fails on medium/high issues)
3. **build-scan-push** – builds the image, runs an OWASP ZAP baseline scan (DAST) against the running container, pushes to Docker Hub (`latest` + short SHA) on `main`
4. **deploy** – creates a kind cluster, applies `k8s/`, waits for the rollout and smoke-tests the API

Required repository secrets: `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`.

## Observability

- **Metrics**: `http_requests_total{method,endpoint,status}` and `http_request_duration_seconds` histogram on `/metrics`
- **Logs**: structured JSON (`level`, `method`, `path`, `status`, `duration_ms`, `request_id`, `trace_id`)
- **Tracing**: OpenTelemetry (Flask auto-instrumentation + custom `store_task` span), exported over OTLP to Jaeger when `OTEL_EXPORTER_OTLP_ENDPOINT` is set

## Security

- **SAST**: Bandit. It flagged `app.run(host="0.0.0.0")` (B104); fixed by reading the host from `HOST`, defaulting to `127.0.0.1`.
- **DAST**: OWASP ZAP baseline scan in CI (report in the `zap-report` artifact).
- Container runs as a non-root user (UID 10001); Kubernetes enforces `runAsNonRoot` and blocks privilege escalation.
