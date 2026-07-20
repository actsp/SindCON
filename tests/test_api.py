def test_api_requires_login(client):
    r = client.get("/api/v1/work-orders")
    assert r.status_code == 401

def test_health_endpoint(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.get_json()
    assert data["status"] == "ok"
    assert data["application"] == "SindCON_ERP"

def test_authenticated_layout_includes_animated_bottom_tabbar(auth):
    r = auth.get("/")
    assert r.status_code == 200
    assert b"data-bottom-tabbar" in r.data
    assert b"animated-tabbar" in r.data
    assert b"tabbar-indicator" in r.data

def test_api_locations(auth):
    r = auth.get("/api/v1/locations")
    assert r.status_code == 200
    assert r.get_json()[0]["name"] == "Portaria"

def test_api_token_allows_bearer_access(auth):
    created = auth.post("/api/v1/api-tokens", json={"name": "Integracao"})
    assert created.status_code == 201
    token = created.get_json()["token"]

    r = auth.application.test_client().get("/api/v1/locations", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.get_json()[0]["name"] == "Portaria"

def test_automation_event_endpoint(auth):
    r = auth.post("/api/v1/automation-events", json={
        "event_type": "external.test",
        "entity_type": "integration",
        "payload": {"source": "pytest"}
    })
    assert r.status_code == 201
    assert r.get_json()["status"] == "pending"

def test_maintenance_kanban_endpoints(auth):
    columns = auth.get("/api/v1/maintenances/kanban/columns")
    assert columns.status_code == 200
    assert [x["id"] for x in columns.get_json()] == ["aberta", "em_andamento", "aguardando_terceiro", "em_aprovacao", "concluida", "cancelada"]

    kanban = auth.get("/api/v1/maintenances/kanban")
    assert kanban.status_code == 200
    assert "columns" in kanban.get_json()
