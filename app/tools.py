"""The only boundary through which the model can access CRM data."""
import hashlib
import json
from typing import Any

import httpx
from pydantic import ValidationError

from app.config import get_settings
from app.schemas import ClientUpdate, MeetingCreate, NoteCreate, TaskCreate, TaskUpdate

TOOL_DEFINITIONS = [
 {"type":"function","name":"search_client","description":"Find clients by a part of their name.","parameters":{"type":"object","properties":{"query":{"type":"string","minLength":1,"maxLength":120}},"required":["query"],"additionalProperties":False},"strict":True},
 {"type":"function","name":"get_client_context","description":"Get client, recent notes and unresolved tasks for a briefing.","parameters":{"type":"object","properties":{"client_id":{"type":"integer","minimum":1}},"required":["client_id"],"additionalProperties":False},"strict":True},
 {"type":"function","name":"list_client_tasks","description":"List all tasks for a client.","parameters":{"type":"object","properties":{"client_id":{"type":"integer","minimum":1}},"required":["client_id"],"additionalProperties":False},"strict":True},
 {"type":"function","name":"list_upcoming_tasks","description":"List unresolved tasks due across all clients in the next number of days.","parameters":{"type":"object","properties":{"days":{"type":"integer","minimum":1,"maximum":60}},"required":["days"],"additionalProperties":False},"strict":True},
 {"type":"function","name":"get_portfolio_pulse","description":"Get factual portfolio pulse: overdue and upcoming tasks, plus clients without open tasks.","parameters":{"type":"object","properties":{"days":{"type":"integer","minimum":1,"maximum":60}},"required":["days"],"additionalProperties":False},"strict":True},
 {"type":"function","name":"get_client_timeline","description":"Get a unified client timeline of meetings, notes and tasks.","parameters":{"type":"object","properties":{"client_id":{"type":"integer","minimum":1}},"required":["client_id"],"additionalProperties":False},"strict":True},
 {"type":"function","name":"create_client_task","description":"Create one task. Use only after client is identified.","parameters":{"type":"object","properties":{"client_id":{"type":"integer","minimum":1},"title":{"type":"string","minLength":3,"maxLength":200},"description":{"type":"string","maxLength":2000},"due_date":{"type":["string","null"],"format":"date"}},"required":["client_id","title","description","due_date"],"additionalProperties":False},"strict":True},
 {"type":"function","name":"update_task","description":"Close a task or move its deadline. Pass null for the field that must remain unchanged.","parameters":{"type":"object","properties":{"task_id":{"type":"integer","minimum":1},"status":{"type":["string","null"],"enum":["open","in_progress","done",None]},"due_date":{"type":["string","null"],"format":"date"}},"required":["task_id","status","due_date"],"additionalProperties":False},"strict":True},
 {"type":"function","name":"add_client_note","description":"Add a factual note to a client record.","parameters":{"type":"object","properties":{"client_id":{"type":"integer","minimum":1},"text":{"type":"string","minLength":3,"maxLength":4000}},"required":["client_id","text"],"additionalProperties":False},"strict":True},
 {"type":"function","name":"add_client_meeting","description":"Record a meeting outcome with agreements, risks and next steps. Use only after client is identified.","parameters":{"type":"object","properties":{"client_id":{"type":"integer","minimum":1},"title":{"type":"string","minLength":3,"maxLength":200},"summary":{"type":"string","minLength":3,"maxLength":4000},"agreements":{"type":"string","maxLength":4000},"risks":{"type":"string","maxLength":4000},"next_steps":{"type":"string","maxLength":4000},"occurred_at":{"type":"string","format":"date"}},"required":["client_id","title","summary","agreements","risks","next_steps","occurred_at"],"additionalProperties":False},"strict":True},
 {"type":"function","name":"update_client","description":"Update only stated fields in a client record; pass null for fields that should not change.","parameters":{"type":"object","properties":{"client_id":{"type":"integer","minimum":1},"industry":{"type":["string","null"]},"status":{"type":["string","null"]},"contact_name":{"type":["string","null"]},"contact_role":{"type":["string","null"]},"contact_email":{"type":["string","null"]},"description":{"type":["string","null"]}},"required":["client_id","industry","status","contact_name","contact_role","contact_email","description"],"additionalProperties":False},"strict":True},
]


class CRMTools:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        s = get_settings(); self.base_url = s.crm_base_url.rstrip("/"); self.timeout = s.request_timeout_seconds
        self.headers = {"Authorization": f"Bearer {s.crm_api_token}"}; self.transport = transport

    async def _request(self, method: str, path: str, *, payload: dict | None = None, params: dict | None = None) -> dict | list:
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout, transport=self.transport) as client:
                response = await client.request(method, path, json=payload, params=params, headers=self.headers if method != "GET" else {})
        except httpx.HTTPError:
            return {"ok": False, "error": "CRM API unavailable"}
        if response.status_code >= 400:
            return {"ok": False, "error": f"CRM API error {response.status_code}"}
        return response.json()

    async def call(self, name: str, args: dict[str, Any]) -> dict | list:
        try:
            if name == "search_client": return await self._request("GET", "/clients/search", params={"q": str(args["query"])})
            if name == "get_client_context": return await self._request("GET", f"/clients/{int(args['client_id'])}/context")
            if name == "list_client_tasks": return await self._request("GET", f"/clients/{int(args['client_id'])}/tasks")
            if name == "list_upcoming_tasks": return await self._request("GET", "/tasks/upcoming", params={"days": int(args["days"])})
            if name == "get_portfolio_pulse": return await self._request("GET", "/portfolio/pulse", params={"days": int(args["days"])})
            if name == "get_client_timeline": return await self._request("GET", f"/clients/{int(args['client_id'])}/timeline")
            if name == "create_client_task":
                raw = {k: args.get(k) for k in ("title","description","due_date")}
                raw["idempotency_key"] = hashlib.sha256(json.dumps({"client_id":args["client_id"], **raw}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
                payload = TaskCreate.model_validate(raw).model_dump(mode="json")
                return await self._request("POST", f"/clients/{int(args['client_id'])}/tasks", payload=payload)
            if name == "update_task":
                payload = TaskUpdate.model_validate({"status": args.get("status"), "due_date": args.get("due_date")}).model_dump(mode="json", exclude_none=True)
                return await self._request("PATCH", f"/tasks/{int(args['task_id'])}", payload=payload)
            if name == "add_client_note":
                payload = NoteCreate.model_validate({"text": args["text"]}).model_dump(mode="json")
                return await self._request("POST", f"/clients/{int(args['client_id'])}/notes", payload=payload)
            if name == "add_client_meeting":
                payload = MeetingCreate.model_validate({k: args[k] for k in ("title", "summary", "agreements", "risks", "next_steps", "occurred_at")}).model_dump(mode="json")
                return await self._request("POST", f"/clients/{int(args['client_id'])}/meetings", payload=payload)
            if name == "update_client":
                payload = ClientUpdate.model_validate({k:v for k,v in args.items() if k != "client_id"}).model_dump(mode="json", exclude_none=True)
                return await self._request("PATCH", f"/clients/{int(args['client_id'])}", payload=payload)
            return {"ok": False, "error": "Unknown tool"}
        except (KeyError, TypeError, ValueError, ValidationError):
            return {"ok": False, "error": "Invalid tool arguments"}
