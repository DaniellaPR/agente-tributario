from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.auth import get_current_user
from app.db import get_conn
from app.services.documents import extract_text_from_upload
from app.services.embeddings import get_embeddings, vector_literal
from app.services.ingest import build_chunks_for_document

router = APIRouter(tags=["documents"])


def _ensure_user(conn, user: dict[str, Any]) -> int | None:
    sub = user.get("sub")
    if not sub:
        return None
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
            (sub, user.get("email"), user.get("name") or user.get("nickname")),
        )
        row = cur.fetchone()
        return row["id"] if row else None


@router.post("/documents/upload")
async def upload_document(file: UploadFile = File(...), user: dict[str, Any] = Depends(get_current_user)):
    filename = file.filename or "documento"
    lower = filename.lower()
    if not (lower.endswith(".pdf") or lower.endswith(".txt") or lower.endswith(".md") or lower.endswith(".csv")):
        raise HTTPException(status_code=400, detail="Por ahora puedes subir archivos PDF, TXT, MD o CSV.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="El archivo está vacío.")
    if len(content) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="El archivo es muy grande. Prueba con uno de hasta 8 MB.")

    doc = extract_text_from_upload(filename, content)
    if len(doc.get("content_text", "")) < 40:
        raise HTTPException(status_code=400, detail="No pude extraer texto útil de ese archivo.")

    with get_conn() as conn:
        user_id = _ensure_user(conn, user)
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO documents (source_id, owner_user_id, origin, url, title, content_type, content_text, content_hash, metadata, is_active)
                VALUES (NULL, %s, 'upload', %s, %s, %s, %s, %s, %s::jsonb, TRUE)
                RETURNING id
                """,
                (user_id, f"upload://{filename}", doc["title"], doc["content_type"], doc["content_text"], doc["content_hash"], '{"uploaded": true}'),
            )
            document_id = cur.fetchone()["id"]

            chunks = build_chunks_for_document(doc["content_text"])
            vectors = get_embeddings([chunk["content"] for chunk in chunks])
            saved = 0
            for chunk, embedding in zip(chunks, vectors):
                if embedding is not None:
                    cur.execute(
                        """
                        INSERT INTO chunks (document_id, source_id, chunk_index, content, content_hash, token_count, embedding, metadata)
                        VALUES (%s, NULL, %s, %s, %s, %s, %s::vector, %s::jsonb)
                        """,
                        (document_id, chunk["chunk_index"], chunk["content"], chunk["content_hash"], chunk["token_count"], vector_literal(embedding), '{"origin":"upload"}'),
                    )
                else:
                    cur.execute(
                        """
                        INSERT INTO chunks (document_id, source_id, chunk_index, content, content_hash, token_count, embedding, metadata)
                        VALUES (%s, NULL, %s, %s, %s, %s, NULL, %s::jsonb)
                        """,
                        (document_id, chunk["chunk_index"], chunk["content"], chunk["content_hash"], chunk["token_count"], '{"origin":"upload"}'),
                    )
                saved += 1

    return {"message": "Documento cargado. Ya puedes hacer preguntas sobre su contenido.", "document_id": document_id, "chunks_saved": saved}
