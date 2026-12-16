from typing import Any

from fastapi import APIRouter, Depends

from app.auth import get_current_user

router = APIRouter(tags=["ingest"])


@router.post("/sources/{source_id}/refresh")
def refresh_source(source_id: int, user: dict[str, Any] = Depends(get_current_user)):
    # La carga/actualización de fuentes se conectará en el siguiente módulo.
    return {
        "message": "La actualización de esta fuente todavía no está disponible. Pronto podrás cargar la información desde aquí.",
        "source_id": source_id,
    }
