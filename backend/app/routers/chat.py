import json
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.config import settings
from app.db import get_conn
from app.services.chat import generate_answer

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=2, max_length=4000)
    conversation_id: int | None = None


def _find_relevant_chunks(conn, question: str, limit: int, user_id: int | None) -> list[dict[str, Any]]:
    # Búsqueda simple por texto sobre el contenido guardado.
    # (Cuando haya embeddings disponibles, se puede mejorar a búsqueda semántica.)
    raw_terms = [t.strip() for t in question.replace("?", " ").replace(",", " ").replace(".", " ").split()]
    terms = [t for t in raw_terms if len(t) >= 4][:5]
    if not terms:
        terms = [question.strip()[:60]]

    where_parts = []
    term_params: list[Any] = []
    for term in terms:
        where_parts.append("c.content ILIKE %s")
        term_params.append(f"%{term}%")

    where_sql = " OR ".join(where_parts) if where_parts else "c.content ILIKE %s"
    if not where_parts:
        term_params.append(f"%{question.strip()[:120]}%")

    # El orden debe coincidir con los marcadores del SQL:
    # usuario, usuario, términos de búsqueda y límite.
    params: list[Any] = [user_id, user_id, *term_params, limit]

    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT c.id, c.content, c.document_id, d.title AS document_title, d.url AS document_url,
                   COALESCE(s.name, 'Documento subido') AS source_name,
                   COALESCE(s.url, d.url) AS source_url,
                   d.fetched_at,
                   d.origin
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            LEFT JOIN sources s ON s.id = c.source_id
            WHERE d.is_active = TRUE
              AND (
                    (d.origin = 'source' AND s.is_active = TRUE)
                    OR (d.origin = 'upload' AND (%s IS NOT NULL AND d.owner_user_id = %s))
              )
              AND ({where_sql})
            ORDER BY d.fetched_at DESC
            LIMIT %s
            """,
            params,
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

        chunks = _find_relevant_chunks(conn, question, settings.max_context_chunks, user_id)

        if not chunks:
            answer = (
                "No encontré información en las fuentes disponibles para responder con seguridad. "
                "Puedo ayudarte mejor si la pregunta está relacionada con las fuentes cargadas o si se actualizan las fuentes."
            )
            sources: list[dict[str, Any]] = []
        else:
            # Respuesta basada en evidencia encontrada (sin inventar).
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

            model_answer = generate_answer(question, chunks)
            if model_answer:
                answer = model_answer
            else:
                answer = (
                    "Encontré información relacionada en las fuentes cargadas, pero no pude redactar una respuesta completa en este momento. "
                    "Te comparto las fuentes relacionadas para que puedas revisarlas:"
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
