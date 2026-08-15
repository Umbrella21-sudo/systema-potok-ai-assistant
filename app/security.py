from fastapi import Header, HTTPException, status

from app.config import get_settings


def require_crm_token(authorization: str | None = Header(default=None)) -> None:
    expected = f"Bearer {get_settings().crm_api_token}"
    if authorization != expected:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid CRM token")
