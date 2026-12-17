from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.auth import get_current_user
from app.db import get_conn
from app.services.embeddings import get_embeddings, vector_literal
from app.services.ingest import build_chunks_for_document, fetch_source_documents

router = APIRouter(tags=["ingest"])


def _save_document_and_chunks(conn, source_id: int, doc: dict[str, Any]) -> tuple[bool, int]:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO documents (source_id, url, title, content_type, content_text, content_hash, fetched_at, metadata, is_active)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, TRUE)
            ON CONFLICT (source_id, content_hash) DO UPDATE
            SET url = EXCLUDED.url,
                title = EXCLUDED.title,
                content_type = EXCLUDED.content_type,
                content_text = EXCLUDED.content_text,
                fetched_at = EXCLUDED.fetched_at,
                is_active = TRUE
            RETURNING id, (xmax = 0) AS inserted
            """,
            (
                source_id,
                doc["url"],
                doc.get("title"),
                doc.get("content_type"),
                doc.get("content_text"),
                doc.get("content_hash"),
                doc.get("fetched_at"),
                "{}",
            ),
        )
        row = cur.fetchone()
        document_id = row["id"]
        inserted = bool(row["inserted"])

        # Reemplazar chunks del documento para mantenerlo actualizado
        cur.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))

        chunks = build_chunks_for_document(doc.get("content_text") or "")
        # Un solo viaje a la API de IA para todo el documento.
        vectors = get_embeddings([chunk["content"] for chunk in chunks])
        saved_chunks = 0
        for chunk, embedding in zip(chunks, vectors):
            if embedding is not None:
                cur.execute(
                    """
                    INSERT INTO chunks (document_id, source_id, chunk_index, content, content_hash, token_count, embedding, metadata)
                    VALUES (%s, %s, %s, %s, %s, %s, %s::vector, %s::jsonb)
                    ON CONFLICT (document_id, chunk_index) DO UPDATE
                    SET content = EXCLUDED.content,
                        content_hash = EXCLUDED.content_hash,
                        token_count = EXCLUDED.token_count,
                        embedding = EXCLUDED.embedding,
                        metadata = EXCLUDED.metadata
                    """,
                    (
                        document_id,
                        source_id,
                        chunk["chunk_index"],
                        chunk["content"],
                        chunk["content_hash"],
                        chunk["token_count"],
                        vector_literal(embedding),
                        "{}",
                    ),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO chunks (document_id, source_id, chunk_index, content, content_hash, token_count, embedding, metadata)
                    VALUES (%s, %s, %s, %s, %s, %s, NULL, %s::jsonb)
                    ON CONFLICT (document_id, chunk_index) DO UPDATE
                    SET content = EXCLUDED.content,
                        content_hash = EXCLUDED.content_hash,
                        token_count = EXCLUDED.token_count,
                        embedding = NULL,
                        metadata = EXCLUDED.metadata
                    """,
                    (
                        document_id,
                        source_id,
                        chunk["chunk_index"],
                        chunk["content"],
                        chunk["content_hash"],
                        chunk["token_count"],
                        "{}",
                    ),
                )
            saved_chunks += 1

    return inserted, saved_chunks


@router.post("/sources/{source_id}/refresh")
def refresh_source(source_id: int, user: dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, url, is_active FROM sources WHERE id = %s", (source_id,))
            source = cur.fetchone()
            if not source:
                raise HTTPException(status_code=404, detail="No se encontró la fuente.")
            if not source["is_active"]:
                raise HTTPException(status_code=400, detail="Esta fuente está desactivada. Actívala para poder actualizarla.")

            cur.execute(
                "INSERT INTO ingestion_jobs (source_id, status) VALUES (%s, 'running') RETURNING id",
                (source_id,),
            )
            job_id = cur.fetchone()["id"]

    try:
        documents = fetch_source_documents(source["url"])
        docs_saved = 0
        chunks_saved = 0

        with get_conn() as conn:
            for doc in documents:
                _, doc_chunks = _save_document_and_chunks(conn, source_id, doc)
                docs_saved += 1
                chunks_saved += doc_chunks

            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE sources
                    SET last_checked_at = NOW(), last_status = 'ok', last_error = NULL, updated_at = NOW()
                    WHERE id = %s
                    """,
                    (source_id,),
                )
                cur.execute(
                    """
                    UPDATE ingestion_jobs
                    SET status = 'ok', finished_at = NOW(), documents_found = %s, documents_saved = %s,
                        chunks_saved = %s, error_message = NULL
                    WHERE id = %s
                    """,
                    (len(documents), docs_saved, chunks_saved, job_id),
                )

        return {
            "message": f"Fuente actualizada. Se guardaron {docs_saved} documentos y {chunks_saved} bloques de información.",
            "source_id": source_id,
            "documents_saved": docs_saved,
            "chunks_saved": chunks_saved,
        }
    except Exception as exc:
        print(f"[ingest] Error actualizando fuente {source_id}: {exc}")
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE sources
                    SET last_checked_at = NOW(), last_status = 'error', last_error = %s, updated_at = NOW()
                    WHERE id = %s
                    """,
                    (str(exc)[:500], source_id),
                )
                cur.execute(
                    """
                    UPDATE ingestion_jobs
                    SET status = 'error', finished_at = NOW(), error_message = %s
                    WHERE id = %s
                    """,
                    (str(exc)[:1000], job_id),
                )
        raise HTTPException(status_code=500, detail="No se pudo actualizar la fuente en este momento. Intenta de nuevo más tarde.")
