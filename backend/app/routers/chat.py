import json
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.config import settings
from app.db import get_conn

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=2, max_length=4000)
    conversation_id: int | None = None


def _find_relevant_chunks(conn, question: str, limit: int) -> list[dict[str, Any]]:
    # Búsqueda simple por texto (base lista). La búsqueda semántica se activa al cargar documentos con embeddings.
    pattern = f"%{question.strip()[:200]}%"
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.id, c.content, c.document_id, d.title AS document_title, d.url AS document_url,
                   s.name AS source_name, s.url AS source_url, d.fetched_at
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            JOIN sources s ON s.id = c.source_id
            WHERE s.is_active = TRUE
              AND d.is_active = TRUE
              AND c.content ILIKE %s
            ORDER BY d.fetched_at DESC
            LIMIT %s
            """,
            (pattern, limit),
        )
        return cur.fetchall()


@router.post("/chat")
def chat(payload: ChatRequest, user: dict[str, Any] = Depends(get_current_user)):
    question = payload.message.strip()

    with get_conn() as conn:
        # Asegura registro del usuario (sin guardar secretos)
        sub = user.get("sub")
        email = user.get("email")
        name = user.get("name") or user.get("nickname")
        user_id = None
        if sub:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (auth0_sub, email, name, last_login_at)
                    VALUES (%s, %s, %s, NOW())
                    ON CONFLICT (auth0_sub) DO UPDATE
                    SET email = EXCLUDED.email,
                        name = COALESCE(EXCLUDED.name, users.name),
                        last_login_at = NOW()
                    RETURNING id
                    """,
                    (sub, email, name),
                )
                row = cur.fetchone()
                user_id = row["id"] if row else None

        # Conversación
        conversation_id = payload.conversation_id
        with conn.cursor() as cur:
            if conversation_id:
                cur.execute(
                    "SELECT id FROM conversations WHERE id = %s AND (user_id = %s OR %s IS NULL)",
                    (conversation_id, user_id, user_id),
                )
                exists = cur.fetchone()
                if not exists:
                    conversation_id = None

            if not conversation_id:
                cur.execute(
                    "INSERT INTO conversations (user_id, title) VALUES (%s, %s) RETURNING id",
                    (user_id, question[:80]),
                )
                conversation_id = cur.fetchone()["id"]

            cur.execute(
                "INSERT INTO messages (conversation_id, role, content, sources) VALUES (%s, 'user', %s, '[]'::jsonb)",
                (conversation_id, question),
            )

        chunks = _find_relevant_chunks(conn, question, settings.max_context_chunks)

        if not chunks:
            answer = (
                "No encontré información en las fuentes disponibles para responder con seguridad. "
                "Puedo ayudarte mejor si la pregunta está relacionada con las fuentes cargadas o si se actualizan las fuentes."
            )
            sources: list[dict[str, Any]] = []
        else:
            # Respuesta segura basada en evidencia encontrada (sin inventar).
            # La redacción con modelo se conectará cuando el servicio de IA esté configurado.
            sources = []
            seen = set()
            for c in chunks:
                url = c["document_url"] or c["source_url"]
                if url in seen:
                    continue
                seen.add(url)
                sources.append(
                    {
                        "name": c["source_name"],
                        "url": url,
                        "document_title": c["document_title"],
                        "fetched_at": c["fetched_at"].isoformat() if c["fetched_at"] else None,
                    }
                )
            answer = (
                "Encontré información relacionada en las fuentes cargadas, pero todavía no tengo suficiente contexto procesado para darte una respuesta completa con seguridad. "
                "Te dejo las fuentes relacionadas para que puedas revisarlas:"
            )

        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO messages (conversation_id, role, content, sources) VALUES (%s, 'assistant', %s, %s::jsonb)",
                (conversation_id, answer, json.dumps(sources)),
            )
            cur.execute("UPDATE conversations SET updated_at = NOW() WHERE id = %s", (conversation_id,))

    return {
        "conversation_id": conversation_id,
        "answer": answer,
        "sources": sources,
    }
