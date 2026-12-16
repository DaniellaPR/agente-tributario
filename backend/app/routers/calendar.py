from datetime import date
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.db import get_conn

router = APIRouter(tags=["calendar"])


class ReminderCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    due_date: date
    notes: str | None = Field(default=None, max_length=1000)


@router.get("/calendar")
def list_calendar(user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, title, description, due_date, period, category, source_name, source_url
                FROM tax_calendar_events
                WHERE is_active = TRUE
                ORDER BY due_date ASC
                LIMIT 100
                """
            )
            items = cur.fetchall()
    return {"items": [
        {
            "id": r["id"],
            "title": r["title"],
            "description": r["description"],
            "due_date": r["due_date"].isoformat() if r["due_date"] else None,
            "period": r["period"],
            "category": r["category"],
            "source_name": r["source_name"],
            "source_url": r["source_url"],
        } for r in items
    ]}


@router.get("/reminders")
def list_reminders(user: dict[str, Any] = Depends(get_current_user)):
    sub = user.get("sub")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE auth0_sub = %s", (sub,))
            u = cur.fetchone()
            if not u:
                return {"items": []}
            cur.execute(
                "SELECT id, title, due_date, notes, is_done FROM reminders WHERE user_id = %s ORDER BY due_date ASC",
                (u["id"],),
            )
            rows = cur.fetchall()
    return {"items": [
        {"id": r["id"], "title": r["title"], "due_date": r["due_date"].isoformat(), "notes": r["notes"], "is_done": r["is_done"]}
        for r in rows
    ]}


@router.post("/reminders", status_code=201)
def create_reminder(payload: ReminderCreate, user: dict[str, Any] = Depends(get_current_user)):
    sub = user.get("sub")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (auth0_sub, email, name, last_login_at)
                VALUES (%s, %s, %s, NOW())
                ON CONFLICT (auth0_sub) DO UPDATE SET last_login_at = NOW(), email = EXCLUDED.email
                RETURNING id
                """,
                (sub, user.get("email"), user.get("name") or user.get("nickname")),
            )
            user_id = cur.fetchone()["id"]
            cur.execute(
                "INSERT INTO reminders (user_id, title, due_date, notes) VALUES (%s, %s, %s, %s) RETURNING id, title, due_date, notes, is_done",
                (user_id, payload.title.strip(), payload.due_date, payload.notes),
            )
            r = cur.fetchone()
    return {"item": {"id": r["id"], "title": r["title"], "due_date": r["due_date"].isoformat(), "notes": r["notes"], "is_done": r["is_done"]}}
