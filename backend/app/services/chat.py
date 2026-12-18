import json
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


def _hf_ready() -> bool:
    return bool((settings.hf_space_url or "").strip())


def _cloudflare_ready() -> bool:
    return bool(settings.cloudflare_account_id and settings.cloudflare_api_token and settings.cloudflare_ai_model)


def _generate_with_hf(question: str, chunks: list[dict[str, Any]]) -> str | None:
    """Llama al Space de Hugging Face (modelo propio Qwen3)."""
    base = settings.hf_space_url.strip().rstrip("/")
    headers = {}
    if (settings.hf_token or "").strip():
        headers["X-HF-Authorization"] = f"Bearer {settings.hf_token.strip()}"

    payload = {"data": [question, _build_context(chunks), 350, 0.1]}
    timeout = httpx.Timeout(max(settings.request_timeout_ms / 1000, 120))

    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            post = client.post(
                f"{base}/gradio_api/call/responder",
                headers=headers,
                json=payload,
            )
            if post.status_code != 200:
                print(f"[chat] HF Space respondió {post.status_code}: {post.text[:300]}")
                return None
            event_id = (post.json() or {}).get("event_id")
            if not event_id:
                print("[chat] HF Space no devolvió event_id")
                return None

            # Gradio devuelve la respuesta por streaming (SSE).
            with client.stream(
                "GET",
                f"{base}/gradio_api/call/responder/{event_id}",
                headers=headers,
            ) as stream:
                if stream.status_code != 200:
                    print(f"[chat] HF stream respondió {stream.status_code}")
                    return None
                event_name = None
                for line in stream.iter_lines():
                    if not line:
                        continue
                    if line.startswith("event:"):
                        event_name = line.split(":", 1)[1].strip()
                        continue
                    if line.startswith("data:"):
                        raw = line.split(":", 1)[1].strip()
                        if not raw:
                            continue
                        try:
                            data = json.loads(raw)
                        except Exception:
                            data = raw
                        if event_name == "complete":
                            if isinstance(data, list) and data:
                                answer = str(data[0] or "").strip()
                                return answer or None
                            if isinstance(data, str):
                                return data.strip() or None
                        if event_name == "error":
                            print(f"[chat] HF Space error: {str(data)[:300]}")
                            return None
    except Exception as exc:
        print(f"[chat] No se pudo usar el modelo propio (HF): {exc}")
        return None
    return None


def _generate_with_cloudflare(question: str, chunks: list[dict[str, Any]]) -> str | None:
    """Fallback opcional (solo si no hay modelo propio configurado)."""
    if not _cloudflare_ready() or not chunks:
        return None

    context = _build_context(chunks)
    prompt = f"""Eres un asistente tributario para Perú.
Responde la pregunta usando SOLO la información del contexto.
No inventes datos, fechas, montos ni normas.
Si el contexto no alcanza para responder con seguridad, dilo con claridad.
Responde en español, claro y directo.

Reglas importantes:
- Copia las fechas y los números EXACTAMENTE como aparecen en el contexto. No los calcules, no los redondees y no los cambies.
- Si el contexto incluye un cronograma, tabla de vencimientos o fechas de declaración, ÚSALO y da la fecha exacta de la fila correspondiente. No digas que no tienes información si la tabla está en el contexto.
- Si la pregunta depende del último dígito del RUC y no lo indican, pregunta cuál es; si lo indican, usa esa fila (por ejemplo, "4 y 5").
- Si hay dos tablas con fechas distintas, usa la del periodo y año que coincidan con la pregunta y avisa que existe otra versión.
- Si preguntan por una fecha específica (por ejemplo un tipo de cambio) y el contexto solo trae otra fecha, dilo claramente y muestra el valor que sí tienes con su fecha. No lo presentes como si fuera el día preguntado. Agrega: para fechas anteriores se puede descargar el PDF mensual de la consulta de tipo de cambio de SUNAT y subirlo como documento.
- Ignora noticias o textos que no tengan relación con la pregunta.
- No escribas una sección "Fuentes": la interfaz ya muestra los enlaces debajo de tu respuesta.
- Escribe en español correcto, sin errores de tecleo.

CONTEXTO:
{context}

PREGUNTA:
{question}

RESPUESTA:"""

    url = f"https://api.cloudflare.com/client/v4/accounts/{settings.cloudflare_account_id}/ai/run/{settings.cloudflare_ai_model}"
    headers = {"Authorization": f"Bearer {settings.cloudflare_api_token}"}
    payload = {
        "messages": [
            {"role": "system", "content": "Responde solo con base en el contexto entregado. Copia fechas y números literalmente. No inventes información."},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": 600,
        "temperature": 0.1,
    }

    try:
        timeout = httpx.Timeout(settings.request_timeout_ms / 1000)
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                print(f"[chat] Cloudflare AI respondió {resp.status_code}: {resp.text[:300]}")
                return None
            data = resp.json()
            result = (data.get("result") or {}) if isinstance(data, dict) else {}
            answer = (result.get("response") or result.get("result") or "").strip()
            if not answer and isinstance(result, str):
                answer = result.strip()
            return answer or None
    except Exception as exc:
        print(f"[chat] No se pudo generar respuesta con IA: {exc}")
        return None


def generate_answer(question: str, chunks: list[dict[str, Any]]) -> str | None:
    """Genera respuesta con el modelo propio (HF Space)."""
    if not chunks:
        return None

    # Línea principal: modelo propio (Hugging Face / Qwen3).
    if _hf_ready():
        answer = _generate_with_hf(question, chunks)
        if answer:
            return answer
        print("[chat] El modelo propio no respondió.")
        return None

    # Solo para desarrollo local si no hay modelo propio configurado.
    return _generate_with_cloudflare(question, chunks)

