from typing import Any

import httpx

from app.config import settings


def _build_context(chunks: list[dict[str, Any]]) -> str:
    parts = []
    for i, c in enumerate(chunks, start=1):
        title = c.get("document_title") or "Documento"
        source = c.get("source_name") or "Fuente"
        url = c.get("document_url") or c.get("source_url") or ""
        content = (c.get("content") or "").strip()
        parts.append(f"[Fuente {i}]\nNombre: {source}\nTítulo: {title}\nURL: {url}\nContenido:\n{content}")
    return "\n\n".join(parts)


def generate_answer(question: str, chunks: list[dict[str, Any]]) -> str | None:
    """Genera respuesta con Ollama usando solo el contexto dado. Devuelve None si no está disponible."""
    base = (settings.ollama_base_url or "").rstrip("/")
    if not base or not chunks:
        return None

    context = _build_context(chunks)
    prompt = f"""Eres un asistente tributario para Perú.
Responde la pregunta usando SOLO la información del contexto.
No inventes datos, fechas, montos ni normas.
Si el contexto no alcanza para responder con seguridad, dilo con claridad.
Responde en español, claro y directo.
Cuando uses una información, menciona la fuente y su enlace.
Al final incluye una sección corta llamada "Fuentes:" con los enlaces usados.

CONTEXTO:
{context}

PREGUNTA:
{question}

RESPUESTA:"""

    try:
        timeout = httpx.Timeout(settings.request_timeout_ms / 1000)
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                f"{base}/api/generate",
                json={
                    "model": settings.ollama_model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.1, "num_predict": 500},
                },
            )
            if resp.status_code != 200:
                print(f"[chat] Ollama respondió {resp.status_code}: {resp.text[:300]}")
                return None
            data = resp.json()
            answer = (data.get("response") or "").strip()
            return answer or None
    except Exception as exc:
        print(f"[chat] No se pudo generar respuesta con el modelo: {exc}")
        return None
