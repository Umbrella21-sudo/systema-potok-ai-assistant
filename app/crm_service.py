from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
import hashlib
import json
import re
import secrets
import sqlite3
import uuid

from fastapi import HTTPException

from app.database import connection
from app.schemas import ClientUpdate, MeetingCreate, NoteCreate, TaskCreate, TaskUpdate


def _one(row, entity="Client"):
    if not row:
        raise HTTPException(404, f"{entity} not found")
    return dict(row)


def _audit(db, client_id: int, action: str, entity_type: str, entity_id: int | None, details: str, actor: str = "AI assistant"):
    db.execute(
        "INSERT INTO audit_events(client_id,action,entity_type,entity_id,details,actor,created_at) VALUES(?,?,?,?,?,?,?)",
        (client_id, action, entity_type, entity_id, details, actor, datetime.now(timezone.utc).isoformat()),
    )


def search_clients(query: str):
    query = query.strip()
    with connection() as db:
        direct = [dict(r) for r in db.execute(
            "SELECT * FROM clients WHERE name LIKE ? OR contact_name LIKE ? OR contact_role LIKE ? OR contact_email LIKE ? ORDER BY name",
            (f"%{query}%", f"%{query}%", f"%{query}%", f"%{query}%"),
        ).fetchall()]
        if direct:
            return direct
        candidates = [dict(r) for r in db.execute("SELECT * FROM clients ORDER BY name").fetchall()]
    needle = _client_name_key(query)
    # Legal forms, contact names and minor typos are common in chat. Suggest only
    # strong matches; weak requests still require the user to clarify.
    scored = []
    for client in candidates:
        score = max(SequenceMatcher(None, needle, _client_name_key(client[field])).ratio() for field in ("name", "contact_name")) if needle else 0
        if score >= 0.78:
            scored.append((score, client))
    return [client for _, client in sorted(scored, key=lambda item: (-item[0], item[1]["name"]))]


def _client_name_key(value: str) -> str:
    normalized = re.sub(r"\b(ооо|ао|пао|зао|ип|llc|inc)\b", "", value.lower())
    return re.sub(r"[^а-яёa-z0-9]", "", normalized)


def get_client(client_id: int):
    with connection() as db:
        return _one(db.execute("SELECT * FROM clients WHERE id=?", (client_id,)).fetchone())


def list_tasks(client_id: int):
    get_client(client_id)
    with connection() as db:
        return [dict(r) for r in db.execute("SELECT * FROM tasks WHERE client_id=? ORDER BY due_date", (client_id,)).fetchall()]


def list_upcoming_tasks(days: int):
    with connection() as db:
        return [dict(r) for r in db.execute(
            "SELECT tasks.* FROM tasks WHERE status != 'done' AND due_date IS NOT NULL "
            "AND due_date BETWEEN date('now') AND date('now', ?) ORDER BY due_date",
            (f"+{days} days",),
        ).fetchall()]


def list_meetings(client_id: int):
    get_client(client_id)
    with connection() as db:
        return [dict(r) for r in db.execute(
            "SELECT * FROM meetings WHERE client_id=? ORDER BY occurred_at DESC, id DESC", (client_id,)
        ).fetchall()]


def list_audit_events(client_id: int):
    get_client(client_id)
    with connection() as db:
        return [dict(r) for r in db.execute(
            "SELECT * FROM audit_events WHERE client_id=? ORDER BY created_at DESC, id DESC LIMIT 100", (client_id,)
        ).fetchall()]


def list_action_requests(client_id: int):
    get_client(client_id)
    with connection() as db:
        return [dict(r) for r in db.execute("SELECT * FROM action_requests WHERE client_id=? ORDER BY requested_at DESC, id DESC LIMIT 100", (client_id,)).fetchall()]


def _meaningful(text: str) -> set[str]:
    return {w for w in re.findall(r"[а-яёa-z0-9]{4,}", text.lower()) if w not in {"следующий", "задача", "клиент", "после", "нужно", "отправить"}}


def _missing_follow_ups(meetings: list[dict], tasks: list[dict]):
    task_words = [_meaningful(f"{t['title']} {t['description']}") for t in tasks]
    missing=[]
    for meeting in meetings:
        words=_meaningful(meeting['next_steps'])
        matched=any(words and (words <= candidate or len(words & candidate) >= max(2, len(words)-1)) for candidate in task_words)
        if not matched: missing.append({"meeting_id":meeting["id"],"next_step":meeting["next_steps"],"occurred_at":meeting["occurred_at"]})
    return missing


def find_missing_follow_ups(client_id: int):
    with connection() as db:
        meetings = [dict(r) for r in db.execute("SELECT id,title,next_steps,occurred_at FROM meetings WHERE client_id=? AND trim(next_steps) != ''", (client_id,))]
        tasks = [dict(r) for r in db.execute("SELECT title,description FROM tasks WHERE client_id=? AND status != 'done'", (client_id,))]
    return _missing_follow_ups(meetings, tasks)


def get_context(client_id: int):
    with connection() as db:
        client = _one(db.execute("SELECT * FROM clients WHERE id=?", (client_id,)).fetchone())
        notes = [dict(r) for r in db.execute("SELECT * FROM notes WHERE client_id=? ORDER BY created_at DESC LIMIT 20", (client_id,)).fetchall()]
        tasks = [dict(r) for r in db.execute("SELECT * FROM tasks WHERE client_id=? AND status != 'done' ORDER BY due_date", (client_id,)).fetchall()]
        meetings = [dict(r) for r in db.execute("SELECT * FROM meetings WHERE client_id=? ORDER BY occurred_at DESC, id DESC LIMIT 10", (client_id,)).fetchall()]
    sources = ([{"type":"note","id":n["id"],"label":f"Note #{n['id']} · {n['created_at'][:10]}"} for n in notes] +
               [{"type":"task","id":t["id"],"label":f"Task #{t['id']}"} for t in tasks] +
               [{"type":"meeting","id":m["id"],"label":f"Meeting #{m['id']} · {m['occurred_at']}"} for m in meetings])
    return {"client": client, "notes": notes, "open_tasks": tasks, "meetings": meetings, "sources": sources, "follow_ups_without_tasks": _missing_follow_ups(meetings, tasks)}


def get_timeline(client_id: int):
    get_client(client_id)
    with connection() as db:
        meetings = [
            {"event_type": "meeting", "occurred_at": f"{r['occurred_at']}T00:00:00+00:00", "title": r["title"],
             "details": " | ".join(part for part in (r["summary"], r["agreements"], r["risks"], r["next_steps"]) if part), "status": None}
            for r in db.execute("SELECT * FROM meetings WHERE client_id=?", (client_id,)).fetchall()
        ]
        notes = [
            {"event_type": "note", "occurred_at": r["created_at"], "title": "Заметка", "details": r["text"], "status": None}
            for r in db.execute("SELECT * FROM notes WHERE client_id=?", (client_id,)).fetchall()
        ]
        tasks = [
            {"event_type": "task", "occurred_at": r["created_at"], "title": r["title"], "details": r["description"], "status": r["status"]}
            for r in db.execute("SELECT * FROM tasks WHERE client_id=?", (client_id,)).fetchall()
        ]
    return sorted([*meetings, *notes, *tasks], key=lambda event: event["occurred_at"], reverse=True)


def get_portfolio_pulse(days: int):
    with connection() as db:
        overdue = [dict(r) for r in db.execute(
            "SELECT * FROM tasks WHERE status != 'done' AND due_date IS NOT NULL AND due_date < date('now') ORDER BY due_date"
        ).fetchall()]
        upcoming = [dict(r) for r in db.execute(
            "SELECT * FROM tasks WHERE status != 'done' AND due_date IS NOT NULL AND due_date BETWEEN date('now') AND date('now', ?) ORDER BY due_date",
            (f"+{days} days",),
        ).fetchall()]
        inactive = [dict(r) for r in db.execute(
            "SELECT * FROM clients WHERE NOT EXISTS (SELECT 1 FROM tasks WHERE tasks.client_id=clients.id AND tasks.status != 'done') ORDER BY name"
        ).fetchall()]
        clients=[dict(r) for r in db.execute("SELECT * FROM clients ORDER BY name")]
        risk_rows=[dict(r) for r in db.execute("SELECT id,client_id,risks,occurred_at FROM meetings WHERE trim(risks) != ''")]
        workload=[dict(r) for r in db.execute("SELECT client_id, COUNT(*) AS open_tasks FROM tasks WHERE status != 'done' GROUP BY client_id ORDER BY open_tasks DESC")]
        follow_up_meetings=[dict(r) for r in db.execute("SELECT id,client_id,title,next_steps,occurred_at FROM meetings WHERE trim(next_steps) != ''")]
        open_tasks=[dict(r) for r in db.execute("SELECT client_id,title,description FROM tasks WHERE status != 'done'")]
    missing=[]
    for client in clients:
        client_id=client["id"]
        client_meetings=[meeting for meeting in follow_up_meetings if meeting["client_id"] == client_id]
        client_tasks=[task for task in open_tasks if task["client_id"] == client_id]
        missing.extend({"client_id":client_id, **follow_up} for follow_up in _missing_follow_ups(client_meetings, client_tasks))
    return {"overdue_tasks": overdue, "upcoming_tasks": upcoming, "clients_without_open_tasks": inactive,
            "clients_without_next_action": inactive, "unresolved_meeting_risks": risk_rows,
            "follow_ups_without_tasks": missing, "workload_concentration": workload}


WRITE_ACTIONS={"create_client_task","update_task","add_client_note","add_client_meeting","update_client"}

def _action_client(action: str, payload: dict) -> int | None:
    if "client_id" in payload: return int(payload["client_id"])
    if action == "update_task":
        with connection() as db:
            row=db.execute("SELECT client_id FROM tasks WHERE id=?", (int(payload["task_id"]),)).fetchone()
        return int(row["client_id"]) if row else None
    return None

def request_action(action: str, payload: dict, actor_id: str, summary: str, ttl_minutes: int = 10):
    if action not in WRITE_ACTIONS: raise ValueError("Unsupported action")
    client_id=_action_client(action,payload); now=datetime.now(timezone.utc); request_id=secrets.token_urlsafe(18); correlation_id=f"ACT-{uuid.uuid4().hex[:10].upper()}"
    canonical=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(",",":")); digest=hashlib.sha256(canonical.encode()).hexdigest()
    with connection() as db:
        db.execute("INSERT INTO action_requests(id,client_id,actor_id,correlation_id,action,payload_json,payload_hash,summary,requested_at,expires_at,status) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (request_id,client_id,actor_id,correlation_id,action,canonical,digest,summary,now.isoformat(),(now+timedelta(minutes=ttl_minutes)).isoformat(),"requested"))
    return get_action_request(request_id)

def get_action_request(request_id: str):
    with connection() as db:
        return _one(db.execute("SELECT * FROM action_requests WHERE id=?",(request_id,)).fetchone(),"Action request")

def cancel_action(request_id: str, actor_id: str):
    with connection() as db:
        changed=db.execute("UPDATE action_requests SET status='cancelled' WHERE id=? AND actor_id=? AND status='requested'",(request_id,actor_id)).rowcount
    if not changed: raise HTTPException(409,"Action cannot be cancelled")
    return get_action_request(request_id)

def claim_action(request_id: str, actor_id: str):
    now=datetime.now(timezone.utc).isoformat()
    with connection() as db:
        row=db.execute("SELECT * FROM action_requests WHERE id=?",(request_id,)).fetchone()
        if not row or row["actor_id"] != actor_id: raise HTTPException(404,"Action request not found")
        if row["status"] != "requested": raise HTTPException(409,"Action was already handled")
        if row["expires_at"] <= now:
            db.execute("UPDATE action_requests SET status='expired' WHERE id=?",(request_id,)); raise HTTPException(410,"Action request expired")
        changed=db.execute("UPDATE action_requests SET status='confirmed',confirmed_at=?,confirmed_by=? WHERE id=? AND status='requested'",(now,actor_id,request_id)).rowcount
        if not changed: raise HTTPException(409,"Action was already handled")
    return get_action_request(request_id)

def finish_action(request_id: str, result: dict | None, failure_reason: str | None = None):
    status="failed" if failure_reason else "executed"; entity_type=entity_id=None
    if result:
        entity_type={"create_client_task":"task","add_client_note":"note","add_client_meeting":"meeting"}.get(get_action_request(request_id)["action"])
        entity_id=result.get("id")
    with connection() as db:
        db.execute("UPDATE action_requests SET status=?,executed_at=?,entity_type=?,entity_id=?,failure_reason=? WHERE id=?",(status,datetime.now(timezone.utc).isoformat(),entity_type,entity_id,failure_reason,request_id))
    return get_action_request(request_id)


def create_task(client_id: int, payload: TaskCreate):
    get_client(client_id)
    now = datetime.now(timezone.utc).isoformat()
    with connection() as db:
        try:
            cursor = db.execute("INSERT INTO tasks(client_id,title,description,status,due_date,created_at,idempotency_key) VALUES(?,?,?,?,?,?,?)", (client_id, payload.title, payload.description, "open", payload.due_date.isoformat() if payload.due_date else None, now, payload.idempotency_key))
            task = dict(db.execute("SELECT * FROM tasks WHERE id=?", (cursor.lastrowid,)).fetchone())
            _audit(db, client_id, "created", "task", task["id"], task["title"])
            return task
        except sqlite3.IntegrityError:
            row = db.execute("SELECT * FROM tasks WHERE idempotency_key=?", (payload.idempotency_key,)).fetchone()
            return _one(row, "Task")


def update_task(task_id: int, payload: TaskUpdate):
    values = payload.model_dump(exclude_none=True)
    if not values:
        raise HTTPException(422, "No task fields to update")
    with connection() as db:
        task = _one(db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone(), "Task")
        assignments = ", ".join(f"{field}=?" for field in values)
        db.execute(f"UPDATE tasks SET {assignments} WHERE id=?", (*[str(v) for v in values.values()], task_id))
        _audit(db, task["client_id"], "updated", "task", task_id, ", ".join(f"{key}={value}" for key, value in values.items()))
    return {**task, **values}


def add_note(client_id: int, payload: NoteCreate):
    get_client(client_id)
    with connection() as db:
        cursor = db.execute("INSERT INTO notes(client_id,text,created_at,author) VALUES(?,?,?,?)", (client_id, payload.text, datetime.now(timezone.utc).isoformat(), payload.author))
        note = dict(db.execute("SELECT * FROM notes WHERE id=?", (cursor.lastrowid,)).fetchone())
        _audit(db, client_id, "created", "note", note["id"], "Added client note", payload.author)
        return note


def add_meeting(client_id: int, payload: MeetingCreate):
    get_client(client_id)
    with connection() as db:
        cursor = db.execute(
            "INSERT INTO meetings(client_id,title,summary,agreements,risks,next_steps,occurred_at,created_at,author) VALUES(?,?,?,?,?,?,?,?,?)",
            (client_id, payload.title, payload.summary, payload.agreements, payload.risks, payload.next_steps,
             payload.occurred_at.isoformat(), datetime.now(timezone.utc).isoformat(), payload.author),
        )
        meeting = dict(db.execute("SELECT * FROM meetings WHERE id=?", (cursor.lastrowid,)).fetchone())
        _audit(db, client_id, "created", "meeting", meeting["id"], meeting["title"], payload.author)
        return meeting


def update_client(client_id: int, payload: ClientUpdate):
    values = payload.model_dump(exclude_none=True)
    if not values:
        raise HTTPException(422, "No fields to update")
    with connection() as db:
        assignments = ", ".join(f"{field}=?" for field in values)
        db.execute(f"UPDATE clients SET {assignments} WHERE id=?", (*[str(v) for v in values.values()], client_id))
        _audit(db, client_id, "updated", "client", client_id, ", ".join(f"{key}={value}" for key, value in values.items()))
    return get_client(client_id)
