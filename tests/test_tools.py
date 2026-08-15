import asyncio
from app.tools import TOOL_DEFINITIONS, CRMTools
def test_tool_schemas_are_strict():
    assert {t["name"] for t in TOOL_DEFINITIONS} == {"search_client","get_client_context","list_client_tasks","list_upcoming_tasks","get_portfolio_pulse","get_client_timeline","create_client_task","update_task","add_client_note","add_client_meeting","update_client"}
    assert all(t["strict"] and t["parameters"]["additionalProperties"] is False for t in TOOL_DEFINITIONS)
    update = next(t for t in TOOL_DEFINITIONS if t["name"] == "update_client")
    assert set(update["parameters"]["required"]) == set(update["parameters"]["properties"])
    task_update = next(t for t in TOOL_DEFINITIONS if t["name"] == "update_task")
    assert set(task_update["parameters"]["required"]) == set(task_update["parameters"]["properties"])
    meeting = next(t for t in TOOL_DEFINITIONS if t["name"] == "add_client_meeting")
    assert set(meeting["parameters"]["required"]) == set(meeting["parameters"]["properties"])
def test_invalid_tool_arguments_are_rejected():
    result = asyncio.run(CRMTools().call("create_client_task", {"client_id":1,"title":"x"}))
    assert result["ok"] is False
def test_unavailable_crm_is_sanitized(monkeypatch):
    monkeypatch.setenv("CRM_BASE_URL", "http://127.0.0.1:8999")
    from app.config import get_settings
    get_settings.cache_clear()
    result = asyncio.run(CRMTools().call("get_client_context", {"client_id":1}))
    assert result == {"ok": False, "error": "CRM API unavailable"}
    get_settings.cache_clear()
