from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse

from app import crm_service
from app.schemas import ActionRequestOut, AuditEventOut, ClientContext, ClientOut, ClientUpdate, MeetingCreate, MeetingOut, NoteCreate, NoteOut, PortfolioPulse, TaskCreate, TaskOut, TaskUpdate, TimelineEvent
from app.security import require_crm_token
from app.seed import seed_database

@asynccontextmanager
async def lifespan(_: FastAPI):
    seed_database()
    yield


app = FastAPI(title="Demo CRM API", version="1.0.0", lifespan=lifespan, docs_url=None)

@app.middleware("http")
async def security_headers(request: Request, call_next):
    if request.headers.get("content-length") and int(request.headers["content-length"]) > 65536:
        raise HTTPException(413, "Request body too large")
    response=await call_next(request)
    for key,value in {"Strict-Transport-Security":"max-age=31536000; includeSubDomains","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","X-Frame-Options":"DENY","Permissions-Policy":"geolocation=(), microphone=(), camera=()","Content-Security-Policy":"default-src 'self'; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'"}.items(): response.headers[key]=value
    return response

@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(
        Path(__file__).parent / "static" / "dashboard.html",
        headers={"Cache-Control": "public, max-age=300, stale-while-revalidate=30"},
    )

@app.get("/docs", include_in_schema=False)
def swagger():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
        swagger_favicon_url="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%232864dc'/%3E%3Cpath d='M9 22V10h7c4 0 7 2 7 6s-3 6-7 6H9zm5-4h2c2 0 3-1 3-2s-1-2-3-2h-2v4z' fill='white'/%3E%3C/svg%3E",
    )

@app.get("/health")
def health(): return {"status": "ok"}

@app.get("/integration/readiness")
def integration_readiness():
    """Public, credential-free hand-off contract for a real CRM adapter."""
    return {
        "current_provider": "demo-sqlite",
        "data_mode": "demo",
        "agent_dependency": "CRM_BASE_URL",
        "contract_url": "/openapi.json",
        "supported_external_adapters": ["Bitrix24", "1C", "amoCRM", "custom REST API"],
        "read_operations": ["client search", "client context", "tasks", "meetings", "timeline", "portfolio pulse"],
        "write_operations": ["create task", "update task", "add note", "add meeting", "update client"],
        "security_requirements": ["server-side credentials only", "least-privilege scope", "allow-list", "audit trail", "human approval for writes"],
        "note": "No external CRM is connected in demo mode; no production data is requested or stored.",
    }

@app.get("/tasks/upcoming", response_model=list[TaskOut])
def upcoming_tasks(days: int = Query(default=14, ge=1, le=60)): return crm_service.list_upcoming_tasks(days)

@app.get("/portfolio/pulse", response_model=PortfolioPulse)
def portfolio_pulse(days: int = Query(default=14, ge=1, le=60)): return crm_service.get_portfolio_pulse(days)

@app.get("/clients/search", response_model=list[ClientOut])
def search(q: str = Query(min_length=1, max_length=120)): return crm_service.search_clients(q)

@app.get("/clients/{client_id}", response_model=ClientOut)
def client(client_id: int): return crm_service.get_client(client_id)

@app.get("/clients/{client_id}/context", response_model=ClientContext)
def context(client_id: int): return crm_service.get_context(client_id)

@app.get("/clients/{client_id}/tasks", response_model=list[TaskOut])
def tasks(client_id: int): return crm_service.list_tasks(client_id)

@app.get("/clients/{client_id}/meetings", response_model=list[MeetingOut])
def meetings(client_id: int): return crm_service.list_meetings(client_id)

@app.get("/clients/{client_id}/timeline", response_model=list[TimelineEvent])
def timeline(client_id: int): return crm_service.get_timeline(client_id)

@app.get("/clients/{client_id}/audit-events", response_model=list[AuditEventOut])
def audit_events(client_id: int): return crm_service.list_audit_events(client_id)

@app.get("/clients/{client_id}/action-requests", response_model=list[ActionRequestOut])
def action_requests(client_id: int): return crm_service.list_action_requests(client_id)

@app.post("/clients/{client_id}/tasks", response_model=TaskOut, dependencies=[Depends(require_crm_token)])
def create_task(client_id: int, payload: TaskCreate): return crm_service.create_task(client_id, payload)

@app.patch("/tasks/{task_id}", response_model=TaskOut, dependencies=[Depends(require_crm_token)])
def patch_task(task_id: int, payload: TaskUpdate): return crm_service.update_task(task_id, payload)

@app.post("/clients/{client_id}/notes", response_model=NoteOut, dependencies=[Depends(require_crm_token)])
def create_note(client_id: int, payload: NoteCreate): return crm_service.add_note(client_id, payload)

@app.post("/clients/{client_id}/meetings", response_model=MeetingOut, dependencies=[Depends(require_crm_token)])
def create_meeting(client_id: int, payload: MeetingCreate): return crm_service.add_meeting(client_id, payload)

@app.patch("/clients/{client_id}", response_model=ClientOut, dependencies=[Depends(require_crm_token)])
def patch_client(client_id: int, payload: ClientUpdate): return crm_service.update_client(client_id, payload)
