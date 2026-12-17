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


def _cloudflare_ready() -> bool:
    return bool(settings.cloudflare_account_id and settings.cloudflare_api_token and settings.cloudflare_ai_model)


def generate_answer(question: str, chunks: list[dict[str, Any]]) -> str | None:
    """Genera respuesta con Cloudflare Workers AI usando solo el contexto dado. Devuelve None si no está disponible."""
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
            # algunos modelos devuelven texto en result directamente
            if not answer and isinstance(result, str):
                answer = result.strip()
            return answer or None
    except Exception as exc:
        print(f"[chat] No se pudo generar respuesta con el modelo: {exc}")
        return None
