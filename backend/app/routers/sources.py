from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.db import get_conn

router = APIRouter(tags=["sources"])


class SourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    url: str = Field(min_length=8, max_length=1000)
    type: str = Field(default="web", max_length=50)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True
    check_frequency_hours: int = Field(default=24, ge=1, le=720)


class SourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    url: str | None = Field(default=None, min_length=8, max_length=1000)
    type: str | None = Field(default=None, max_length=50)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None
    check_frequency_hours: int | None = Field(default=None, ge=1, le=720)


def _row_to_source(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "url": row["url"],
        "type": row["type"],
        "description": row["description"],
        "is_active": row["is_active"],
        "check_frequency_hours": row["check_frequency_hours"],
        "last_checked_at": row["last_checked_at"].isoformat() if row["last_checked_at"] else None,
        "last_status": row["last_status"],
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
    }


@router.get("/sources")
def list_sources(user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, url, type, description, is_active, check_frequency_hours,
                       last_checked_at, last_status, created_at, updated_at
                FROM sources
                ORDER BY is_active DESC, name ASC
                """
            )
            rows = cur.fetchall()
    return {"items": [_row_to_source(r) for r in rows]}


@router.post("/sources", status_code=201)
def create_source(payload: SourceCreate, user: dict[str, Any] = Depends(get_current_user)):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO sources (name, url, type, description, is_active, check_frequency_hours)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id, name, url, type, description, is_active, check_frequency_hours,
                              last_checked_at, last_status, created_at, updated_at
                    """,
                    (
                        payload.name.strip(),
                        payload.url.strip(),
                        payload.type.strip(),
                        payload.description.strip() if payload.description else None,
                        payload.is_active,
                        payload.check_frequency_hours,
                    ),
                )
                row = cur.fetchone()
    except Exception as exc:
        msg = str(exc).lower()
        if "sources_url_unique" in msg or "duplicate" in msg:
            raise HTTPException(status_code=409, detail="Esta fuente ya fue agregada.")
        print(f"[sources] Error creando fuente: {exc}")
        raise HTTPException(status_code=500, detail="No se pudo guardar la fuente. Intenta de nuevo.")
    return {"item": _row_to_source(row)}


@router.patch("/sources/{source_id}")
def update_source(source_id: int, payload: SourceUpdate, user: dict[str, Any] = Depends(get_current_user)):
    data = payload.model_dump(exclude_none=True)
    if not data:
        raise HTTPException(status_code=400, detail="No hay cambios para guardar.")

    allowed = {"name", "url", "type", "description", "is_active", "check_frequency_hours"}
    sets = []
    values: list[Any] = []
    for key, value in data.items():
        if key in allowed:
            sets.append(f"{key} = %s")
            values.append(value.strip() if isinstance(value, str) else value)
    if not sets:
        raise HTTPException(status_code=400, detail="No hay cambios válidos para guardar.")

    sets.append("updated_at = NOW()")
    values.append(source_id)

    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    UPDATE sources
                    SET {', '.join(sets)}
                    WHERE id = %s
                    RETURNING id, name, url, type, description, is_active, check_frequency_hours,
                              last_checked_at, last_status, created_at, updated_at
                    """,
                    values,
                )
                row = cur.fetchone()
    except Exception as exc:
        msg = str(exc).lower()
        if "sources_url_unique" in msg or "duplicate" in msg:
            raise HTTPException(status_code=409, detail="Ya existe otra fuente con ese enlace.")
        print(f"[sources] Error actualizando fuente: {exc}")
        raise HTTPException(status_code=500, detail="No se pudo actualizar la fuente. Intenta de nuevo.")

    if not row:
        raise HTTPException(status_code=404, detail="No se encontró la fuente.")
    return {"item": _row_to_source(row)}
