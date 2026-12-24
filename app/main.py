import json
import logging
import os
import sys
import time
import uuid

from flask import Flask, g, jsonify, request
from opentelemetry import trace
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

SERVICE_NAME = os.getenv("SERVICE_NAME", "task-api")


provider = TracerProvider(resource=Resource.create({"service.name": SERVICE_NAME}))
if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
elif os.getenv("TRACE_CONSOLE", "false") == "true":
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(__name__)


class JsonFormatter(logging.Formatter):
    def format(self, record):
        entry = {"ts": self.formatTime(record), "level": record.levelname,
                 "service": SERVICE_NAME, "msg": record.getMessage()}
        entry.update(getattr(record, "extra_fields", {}))
        return json.dumps(entry)


handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
logger = logging.getLogger(SERVICE_NAME)
logger.addHandler(handler)
logger.setLevel(logging.INFO)

REQUESTS = Counter("http_requests_total", "Total HTTP requests",
                   ["method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency",
                    ["method", "endpoint"])

app = Flask(__name__)
FlaskInstrumentor().instrument_app(app, excluded_urls="metrics")

tasks = {}


@app.before_request
def start_timer():
    g.start = time.perf_counter()
    g.request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))


@app.after_request
def record(response):
    elapsed = time.perf_counter() - g.start
    endpoint = request.url_rule.rule if request.url_rule else "unknown"
    if endpoint not in ("/health", "/metrics"):
        REQUESTS.labels(request.method, endpoint, response.status_code).inc()
        LATENCY.labels(request.method, endpoint).observe(elapsed)
    if endpoint != "/metrics":
        span = trace.get_current_span().get_span_context()
        level = logging.ERROR if response.status_code >= 500 else (
            logging.WARNING if response.status_code >= 400 else logging.INFO)
        logger.log(level, "request", extra={"extra_fields": {
            "request_id": g.request_id, "method": request.method,
            "path": request.path, "status": response.status_code,
            "duration_ms": round(elapsed * 1000, 2),
            "trace_id": format(span.trace_id, "032x")}})
    response.headers["X-Request-ID"] = g.request_id
    response.headers["X-Request-ID"] = g.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
    return response


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


@app.get("/tasks")
def list_tasks():
    return jsonify(list(tasks.values()))


@app.post("/tasks")
def create_task():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    if not title:
        return jsonify(error="title is required"), 400
    with tracer.start_as_current_span("store_task"):
        task = {"id": str(uuid.uuid4()), "title": title, "done": False}
        tasks[task["id"]] = task
    return jsonify(task), 201


@app.get("/tasks/<task_id>")
def get_task(task_id):
    task = tasks.get(task_id)
    return (jsonify(task), 200) if task else (jsonify(error="not found"), 404)


@app.put("/tasks/<task_id>")
def update_task(task_id):
    task = tasks.get(task_id)
    if not task:
        return jsonify(error="not found"), 404
    data = request.get_json(silent=True) or {}
    if "done" in data and not isinstance(data["done"], bool):
        return jsonify(error="done must be true or false"), 400
    if "title" in data:
        task["title"] = str(data["title"]).strip() or task["title"]
    if "done" in data:
        task["done"] = data["done"]
    return jsonify(task)


@app.delete("/tasks/<task_id>")
def delete_task(task_id):
    if tasks.pop(task_id, None) is None:
        return jsonify(error="not found"), 404
    return "", 204


if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")))
