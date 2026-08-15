def auth(): return {"Authorization":"Bearer test-token"}
def test_health(client): assert client.get("/health").json() == {"status":"ok"}
def test_dashboard_is_available(client):
    response = client.get("/")
    assert response.status_code == 200 and "AI Project Assistant" in response.text
def test_integration_readiness_is_explicitly_demo_and_secret_free(client):
    payload = client.get("/integration/readiness").json()
    assert payload["current_provider"] == "demo-sqlite" and payload["data_mode"] == "demo"
    assert payload["contract_url"] == "/openapi.json" and "CRM_API_TOKEN" not in str(payload)
def test_search_client(client):
    response = client.get("/clients/search", params={"q":"Альфа"}); assert response.status_code == 200; assert response.json()[0]["name"] == "ООО Альфа"
def test_search_client_suggests_legal_form_typo(client):
    response = client.get("/clients/search", params={"q":"ООО Вектор"})
    assert response.status_code == 200 and [item["name"] for item in response.json()] == ["АО Вектор"]
def test_search_client_finds_contact_and_contact_typo(client):
    anna = client.get("/clients/search", params={"q":"Анна Смирнова"})
    maria = client.get("/clients/search", params={"q":"Маня Белова"})
    assert [item["name"] for item in anna.json()] == ["ООО Альфа"]
    assert [item["name"] for item in maria.json()] == ["ООО Орион"]
def test_context(client):
    response = client.get("/clients/1/context"); assert response.status_code == 200; assert response.json()["notes"] and response.json()["open_tasks"] and response.json()["meetings"]
def test_create_task_and_duplicate(client):
    payload={"title":"Отправить КП","description":"После встречи","due_date":"2026-08-18","idempotency_key":"unique-test-key"}
    first=client.post("/clients/1/tasks",json=payload,headers=auth()); second=client.post("/clients/1/tasks",json=payload,headers=auth())
    assert first.status_code == second.status_code == 200; assert first.json()["id"] == second.json()["id"]
def test_create_note(client): assert client.post("/clients/1/notes",json={"text":"Подтвердили пилот"},headers=auth()).status_code == 200
def test_mutations_are_audited(client):
    created = client.post("/clients/1/notes", json={"text":"Запись для аудита"}, headers=auth())
    events = client.get("/clients/1/audit-events")
    assert created.status_code == 200 and events.status_code == 200
    assert any(event["entity_type"] == "note" and event["entity_id"] == created.json()["id"] for event in events.json())
def test_meeting_timeline_and_portfolio_pulse(client):
    payload = {"title":"Итоги пилота","summary":"Подтвердили старт.","agreements":"Прислать матрицу ролей.","risks":"Нет методики оценки.","next_steps":"Отправить КП.","occurred_at":"2026-08-15"}
    meeting = client.post("/clients/1/meetings", json=payload, headers=auth())
    assert meeting.status_code == 200 and meeting.json()["risks"] == payload["risks"]
    timeline = client.get("/clients/1/timeline")
    assert timeline.status_code == 200 and {event["event_type"] for event in timeline.json()} >= {"meeting", "note", "task"}
    pulse = client.get("/portfolio/pulse", params={"days":14})
    assert pulse.status_code == 200 and "upcoming_tasks" in pulse.json()
def test_upcoming_tasks_and_task_update(client):
    upcoming = client.get("/tasks/upcoming", params={"days":14})
    assert upcoming.status_code == 200 and upcoming.json()
    updated = client.patch("/tasks/1", json={"status":"done"}, headers=auth())
    assert updated.status_code == 200 and updated.json()["status"] == "done"
    assert client.patch("/tasks/1", json={}, headers=auth()).status_code == 422
def test_invalid_token(client): assert client.post("/clients/1/notes",json={"text":"Подтвердили пилот"}).status_code == 401
def test_unknown_client_and_invalid_input(client):
    assert client.get("/clients/999").status_code == 404
    assert client.post("/clients/1/tasks",json={"title":"x","idempotency_key":"short"},headers=auth()).status_code == 422
def test_action_requests_do_not_expose_actor_and_have_correlation_id(client):
    from app import crm_service
    action=crm_service.request_action("add_client_note", {"client_id":1,"text":"audit correlation"}, "telegram:private", "Добавить заметку")
    data=client.get("/clients/1/action-requests").json()[0]
    assert data["correlation_id"].startswith("ACT-") and "actor_id" not in data and action["correlation_id"] == data["correlation_id"]
