import json
import re
import unicodedata
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.config import settings
from app.db import get_conn
from app.services.chat import generate_answer
from app.services.cronograma import resolve_cronograma
from app.services.embeddings import get_embedding, vector_literal

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=2, max_length=4000)
    conversation_id: int | None = None


STOPWORDS = {
    "cuando", "deber", "podria", "tengo", "tiene", "para", "como", "donde", "cual", "cuales",
    "indicar", "realizar", "necesito", "quiero", "sabe", "segun", "ayer", "hoy", "mes", "ano",
    "del", "los", "las", "una", "uno", "por", "con", "que", "the", "and", "porque", "sobre",
}

# Palabras clave tributarias: pesan más al ordenar los resultados.
HIGH_VALUE_STEMS = {
    "ruc", "fecha", "decla", "novie", "dicie", "venci", "crono", "oblig",
    "mensu", "prese", "igv", "sunat", "perio", "renta",
}

ACTIVE_FILTER = """
    d.is_active = TRUE
    AND (
        (d.origin = 'source' AND s.is_active = TRUE)
        OR (d.origin = 'upload' AND (%s IS NOT NULL AND d.owner_user_id = %s))
    )
"""

SELECT_COLUMNS = """
    c.id, c.content, c.document_id, d.title AS document_title, d.url AS document_url,
    COALESCE(s.name, 'Documento subido') AS source_name,
    COALESCE(s.url, d.url) AS source_url,
    d.fetched_at,
    d.origin
"""


def _search_terms(question: str) -> list[str]:
    """Saca raíces cortas de las palabras para encontrar también 'declaración' con 'declarar'."""
    plain = unicodedata.normalize("NFKD", question.lower()).encode("ascii", "ignore").decode()
    words = re.findall(r"[a-z0-9]+", plain)
    stems: list[str] = []
    for word in words:
        if len(word) < 3 or word in STOPWORDS:
            continue
        stem = word[:5]
        if stem in STOPWORDS or stem in stems:
            continue
        stems.append(stem)
        if len(stems) >= 8:
            break
    return stems or [plain.strip()[:5] or "a"]


def _text_chunks(conn, question: str, limit: int, user_id: int | None) -> list[dict[str, Any]]:
    stems = _search_terms(question)
    patterns = [f"%{stem}%" for stem in stems]
    score_parts = [
        f"(CASE WHEN c.content ILIKE %s THEN {2 if stem in HIGH_VALUE_STEMS else 1} ELSE 0 END)"
        for stem in stems
    ]
    where_terms = " OR ".join("c.content ILIKE %s" for _ in stems)
    # El SELECT (puntaje) aparece antes del WHERE, así que esos marcadores van primero.
    params: list[Any] = [*patterns, user_id, user_id, *patterns, limit * 2]

    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT {SELECT_COLUMNS}, ({' + '.join(score_parts)}) AS text_score
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            LEFT JOIN sources s ON s.id = c.source_id
            WHERE {ACTIVE_FILTER}
              AND ({where_terms})
            ORDER BY text_score DESC, d.fetched_at DESC
            LIMIT %s
            """,
            params,
        )
        return cur.fetchall()


def _vector_chunks(conn, question: str, limit: int, user_id: int | None) -> list[dict[str, Any]]:
    embedding = get_embedding(question)
    if embedding is None:
        return []
    literal = vector_literal(embedding)
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT {SELECT_COLUMNS}, (1 - (c.embedding <=> %s::vector)) AS vector_score
                FROM chunks c
                JOIN documents d ON d.id = c.document_id
                LEFT JOIN sources s ON s.id = c.source_id
                WHERE {ACTIVE_FILTER}
                  AND c.embedding IS NOT NULL
                ORDER BY c.embedding <=> %s::vector
                LIMIT %s
                """,
                [literal, user_id, user_id, literal, limit * 2],
            )
            return cur.fetchall()
    except Exception as exc:
        # Si hay un problema con los vectores, seguimos con la búsqueda por texto.
        print(f"[chat] Búsqueda semántica no disponible: {str(exc)[:200]}")
        return []


MONTHS = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


def _domain_boost(item: dict[str, Any], question: str) -> float:
    """Prioriza cronogramas vigentes sobre noticias o páginas del portal anterior."""
    content = (item.get("content") or "").lower()
    title = (item.get("document_title") or "").lower()
    url = (item.get("document_url") or "").lower()
    text = f"{content} {title} {url}"
    boost = 0.0

    year = re.search(r"\b(20\d{2})\b", question)
    if year and year.group(1) in text:
        boost += 4
    if "cronograma" in text:
        boost += 4
    if "vencimiento" in text:
        boost += 2
    for month in MONTHS:
        if month in question.lower() and month in text:
            boost += 2
            break
    if "portalanterior" in url or "/anterior" in url:
        boost -= 5

    return boost


def _find_relevant_chunks(conn, question: str, limit: int, user_id: int | None) -> list[dict[str, Any]]:
    """Combina coincidencia de palabras con similitud semántica."""
    text_rows = _text_chunks(conn, question, limit, user_id)
    vector_rows = _vector_chunks(conn, question, limit, user_id)

    merged: dict[int, dict[str, Any]] = {}
    for row in text_rows:
        item = dict(row)
        item["rank"] = float(item.get("text_score") or 0)
        merged[item["id"]] = item

    for row in vector_rows:
        item = dict(row)
        semantic = float(item.get("vector_score") or 0)
        if item["id"] in merged:
            merged[item["id"]]["rank"] += semantic * 3
        else:
            item["rank"] = semantic * 3
            merged[item["id"]] = item

    for item in merged.values():
        item["rank"] += _domain_boost(item, question)

    ordered = sorted(merged.values(), key=lambda item: item["rank"], reverse=True)
    selected = ordered[:limit]
    for item in selected:
        print(
            f"[chat] contexto elegido: {item.get('source_name')} | "
            f"{item.get('document_title')} | {item.get('document_url')} | "
            f"{str(item.get('content') or '')[:300].replace(chr(10), ' ')}"
        )
    return selected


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

            # Para cronogramas la fecha se lee directo de la tabla: el modelo suele
            # confundir columnas o filas y puede dar una fecha equivocada.
            resolved = resolve_cronograma(question, chunks)
            if resolved:
                answer = resolved["answer"]
                c = resolved["chunk"]
                url = c.get("document_url") or c.get("source_url")
                sources = [
                    {
                        "name": c.get("source_name"),
                        "url": url,
                        "document_title": c.get("document_title"),
                        "fetched_at": c["fetched_at"].isoformat() if c.get("fetched_at") else None,
                    }
                ]
                print("[chat] fecha tomada directamente del cronograma de SUNAT")
            else:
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
