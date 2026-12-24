import pytest

from app.main import app, tasks


@pytest.fixture
def client():
    tasks.clear()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok"}


def test_create_and_get_task(client):
    r = client.post("/tasks", json={"title": "Write Dockerfile"})
    assert r.status_code == 201
    task = r.get_json()
    assert task["title"] == "Write Dockerfile" and task["done"] is False
    r = client.get(f"/tasks/{task['id']}")
    assert r.status_code == 200


def test_create_task_requires_title(client):
    assert client.post("/tasks", json={}).status_code == 400


def test_update_and_delete_task(client):
    task_id = client.post("/tasks", json={"title": "CI"}).get_json()["id"]
    r = client.put(f"/tasks/{task_id}", json={"done": True})
    assert r.get_json()["done"] is True
    assert client.delete(f"/tasks/{task_id}").status_code == 204
    assert client.get(f"/tasks/{task_id}").status_code == 404


def test_list_tasks(client):
    client.post("/tasks", json={"title": "a"})
    client.post("/tasks", json={"title": "b"})
    assert len(client.get("/tasks").get_json()) == 2


def test_update_rejects_non_boolean_done(client):
    task_id = client.post("/tasks", json={"title": "CI"}).get_json()["id"]
    r = client.put(f"/tasks/{task_id}", json={"done": "false"})
    assert r.status_code == 400


def test_metrics(client):
    client.get("/tasks")
    client.get("/health")
    body = client.get("/metrics").get_data(as_text=True)
    assert 'endpoint="/tasks"' in body
    assert 'endpoint="/health"' not in body


def test_request_id_is_returned(client):
    r = client.get("/health", headers={"X-Request-ID": "abc"})
    assert r.headers["X-Request-ID"] == "abc"


def test_health_is_not_counted_in_metrics(client):
    client.get("/health")
    body = client.get("/metrics").get_data(as_text=True)
    assert 'endpoint="/health"' not in body
