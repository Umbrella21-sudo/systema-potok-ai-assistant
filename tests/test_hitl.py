import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from app import crm_service
from app.agent import ProjectAgent
from app.crm_api import app
from app.tools import CRMTools


class FakeResponses:
    async def create(self, **_):
        call=SimpleNamespace(type="function_call", name="add_client_note", arguments=json.dumps({"client_id":1,"text":"HITL test note"}), call_id="call-1")
        return SimpleNamespace(output=[call], output_text="")


class FakeOpenAI:
    responses=FakeResponses()


def test_write_requires_confirmation_and_executes_once():
    tools=CRMTools(transport=httpx.ASGITransport(app=app))
    agent=ProjectAgent(tools=tools,client=FakeOpenAI())
    preview=asyncio.run(agent.reply("добавь заметку", "telegram:42"))
    request_id=preview.rsplit("Код подтверждения: ",1)[1]
    assert "Подтвердить" in preview
    before=crm_service.get_context(1)["notes"]
    assert not any(n["text"]=="HITL test note" for n in before)
    assert "Готово" in asyncio.run(agent.confirm(request_id,"telegram:42"))
    assert any(n["text"]=="HITL test note" for n in crm_service.get_context(1)["notes"])
    with pytest.raises(Exception): asyncio.run(agent.confirm(request_id,"telegram:42"))


def test_cancel_owner_and_expiry_do_not_mutate():
    pending=crm_service.request_action("add_client_note",{"client_id":1,"text":"cancelled"},"telegram:42","Добавить заметку")
    with pytest.raises(Exception): crm_service.cancel_action(pending["id"],"telegram:99")
    assert crm_service.cancel_action(pending["id"],"telegram:42")["status"]=="cancelled"
    expired=crm_service.request_action("add_client_note",{"client_id":1,"text":"expired"},"telegram:42","Добавить заметку",ttl_minutes=-1)
    with pytest.raises(Exception): crm_service.claim_action(expired["id"],"telegram:42")


def test_sources_and_missing_follow_up_are_real_and_do_not_create_task():
    context=crm_service.get_context(1)
    assert all(item["id"]>0 for item in context["sources"])
    crm_service.add_meeting(1, __import__("app.schemas",fromlist=["MeetingCreate"]).MeetingCreate(title="Follow-up",summary="Итоги",next_steps="Провести сверку матрицы ролей",occurred_at="2026-08-15"))
    missing=crm_service.find_missing_follow_ups(1)
    assert any("матрицы ролей" in item["next_step"] for item in missing)
    assert not any("сверку матрицы ролей" in t["title"].lower() for t in crm_service.list_tasks(1))
