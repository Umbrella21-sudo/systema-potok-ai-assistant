from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

TaskStatus = Literal["open", "in_progress", "done"]


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; name: str; industry: str; status: str
    contact_name: str; contact_role: str; contact_email: EmailStr; description: str


class NoteOut(BaseModel):
    id: int; client_id: int; text: str; created_at: datetime; author: str


class TaskOut(BaseModel):
    id: int; client_id: int; title: str; description: str; status: TaskStatus
    due_date: date | None; created_at: datetime


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=2000)
    due_date: date | None = None
    idempotency_key: str = Field(min_length=8, max_length=128)


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: TaskStatus | None = None
    due_date: date | None = None


class NoteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=4000)
    author: str = Field(default="AI assistant", min_length=2, max_length=100)


class MeetingOut(BaseModel):
    id: int; client_id: int; title: str; summary: str; agreements: str; risks: str; next_steps: str
    occurred_at: date; created_at: datetime; author: str


class MeetingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=3, max_length=200)
    summary: str = Field(min_length=3, max_length=4000)
    agreements: str = Field(default="", max_length=4000)
    risks: str = Field(default="", max_length=4000)
    next_steps: str = Field(default="", max_length=4000)
    occurred_at: date
    author: str = Field(default="AI assistant", min_length=2, max_length=100)


class TimelineEvent(BaseModel):
    event_type: Literal["meeting", "note", "task"]
    occurred_at: datetime
    title: str
    details: str
    status: str | None = None


class PortfolioPulse(BaseModel):
    overdue_tasks: list[TaskOut]
    upcoming_tasks: list[TaskOut]
    clients_without_open_tasks: list[ClientOut]
    clients_without_next_action: list[ClientOut] = []
    unresolved_meeting_risks: list[dict] = []
    follow_ups_without_tasks: list[dict] = []
    workload_concentration: list[dict] = []


class AuditEventOut(BaseModel):
    id: int; client_id: int; action: str; entity_type: str; entity_id: int | None
    details: str; actor: str; created_at: datetime


class ClientUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    industry: str | None = Field(default=None, min_length=2, max_length=120)
    status: str | None = Field(default=None, min_length=2, max_length=60)
    contact_name: str | None = Field(default=None, min_length=2, max_length=120)
    contact_role: str | None = Field(default=None, min_length=2, max_length=120)
    contact_email: EmailStr | None = None
    description: str | None = Field(default=None, min_length=3, max_length=2000)


class ClientContext(BaseModel):
    client: ClientOut
    notes: list[NoteOut]
    open_tasks: list[TaskOut]
    meetings: list[MeetingOut]
    sources: list[dict] = []
    follow_ups_without_tasks: list[dict] = []


class ActionRequestOut(BaseModel):
    id: str; client_id: int | None; correlation_id: str; action: str; summary: str
    requested_at: datetime; expires_at: datetime; confirmation_required: bool
    confirmed_at: datetime | None = None; confirmed_by: str | None = None
    executed_at: datetime | None = None; status: str; entity_type: str | None = None
    entity_id: int | None = None; failure_reason: str | None = None
