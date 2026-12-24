"""Task API - a small REST API used to practice DevOps end-to-end."""
import os
import uuid

from flask import Flask, jsonify, request

app = Flask(__name__)


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


tasks = {}  # in-memory storage: {id: {"id", "title", "done"}}


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/tasks")
def list_tasks():
    return jsonify(list(tasks.values()))


@app.post("/tasks")
def create_task():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    if not title:
        return jsonify(error="title is required"), 400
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
    if "title" in data:
        task["title"] = str(data["title"]).strip() or task["title"]
    if "done" in data:
        if not isinstance(data["done"], bool):
            return jsonify({"error": "done must be a boolean"}), 400
        task["done"] = data["done"]

    return jsonify(task)


@app.delete("/tasks/<task_id>")
def delete_task(task_id):
    if tasks.pop(task_id, None) is None:
        return jsonify(error="not found"), 404
    return "", 204


if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")))
