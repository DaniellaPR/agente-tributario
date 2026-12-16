from typing import Any

from fastapi import APIRouter, Depends

from app.auth import get_current_user
from app.db import get_conn

router = APIRouter(tags=["summary"])


@router.get("/summary")
def summary(user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*)::int AS total FROM sources WHERE is_active = TRUE")
            active_sources = cur.fetchone()["total"]
            cur.execute("SELECT COUNT(*)::int AS total FROM documents WHERE is_active = TRUE")
            documents = cur.fetchone()["total"]
            cur.execute("SELECT COUNT(*)::int AS total FROM messages WHERE role = 'user'")
            questions = cur.fetchone()["total"]
            cur.execute("SELECT COUNT(*)::int AS total FROM reminders WHERE is_done = FALSE")
            pending_reminders = cur.fetchone()["total"]
    return {
        "active_sources": active_sources,
        "documents": documents,
        "questions": questions,
        "pending_reminders": pending_reminders,
    }
