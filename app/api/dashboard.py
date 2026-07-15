"""Rutas del dashboard web (Jinja2 + Bootstrap 5 + Chart.js)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.setting import Setting

_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))

router = APIRouter(tags=["dashboard"])


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    settings = get_settings()
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "app_name": settings.app_name,
            "ai_report": Setting.get(db, "last_ai_report"),
            "ai_report_date": Setting.get(db, "last_ai_report_date"),
            "origins": settings.origins,
            "destinations": settings.destinations,
        },
    )
