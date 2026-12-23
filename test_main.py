import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from main import app, get_session


@pytest.fixture(name="client")
def client_fixture():
    # a temporary database in memory, so tests never touch tasks.db
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    yield TestClient(app)
    app.dependency_overrides.clear()


def login_headers(client, username):
    client.post("/register", json={"username": username, "password": "password123"})
    response = client.post(
        "/login", data={"username": username, "password": "password123"}
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_tasks_require_login(client):
    assert client.get("/tasks").status_code == 401


def test_create_and_list_task(client):
    headers = login_headers(client, "alice")
    created = client.post("/tasks", json={"title": "Buy milk"}, headers=headers)
    assert created.status_code == 201
    listed = client.get("/tasks", headers=headers).json()
    assert len(listed) == 1
    assert listed[0]["title"] == "Buy milk"


def test_empty_title_rejected(client):
    headers = login_headers(client, "alice")
    response = client.post("/tasks", json={"title": ""}, headers=headers)
    assert response.status_code == 422


def test_users_cannot_see_each_others_tasks(client):
    alice = login_headers(client, "alice")
    bob = login_headers(client, "bob")
    task = client.post("/tasks", json={"title": "Secret"}, headers=alice).json()
    assert client.get("/tasks", headers=bob).json() == []
    assert client.get(f"/tasks/{task['id']}", headers=bob).status_code == 404