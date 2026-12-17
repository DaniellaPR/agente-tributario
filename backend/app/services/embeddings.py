from typing import Any

import httpx

from app.config import settings


def _ready() -> bool:
    return bool(
        settings.cloudflare_account_id.strip()
        and settings.cloudflare_api_token.strip()
        and settings.cloudflare_embedding_model.strip()
    )


def vector_literal(vector: list[float]) -> str:
    """Convierte una lista de números al formato que espera pgvector."""
    return "[" + ",".join(str(float(x)) for x in vector) + "]"


def get_embeddings(texts: list[str]) -> list[list[float] | None]:
    """Obtiene varios embeddings en una sola llamada (mucho más rápido)."""
    if not texts or not _ready():
        return [None] * len(texts)

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/"
        f"{settings.cloudflare_account_id}/ai/run/{settings.cloudflare_embedding_model}"
    )
    headers = {"Authorization": f"Bearer {settings.cloudflare_api_token}"}
    payload = {"text": [t[:4000] for t in texts]}

    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                print(f"[embeddings] Cloudflare respondió {resp.status_code}: {resp.text[:200]}")
                return [None] * len(texts)
            data: dict[str, Any] = resp.json()
            result = data.get("result") or {}
            rows = result.get("data") if isinstance(result, dict) else None
            if isinstance(rows, list) and rows:
                vectors: list[list[float] | None] = []
                for row in rows:
                    if isinstance(row, list) and row:
                        try:
                            vectors.append([float(x) for x in row])
                            continue
                        except (TypeError, ValueError):
                            pass
                    vectors.append(None)
                # Algunos modelos devuelven menos filas de las pedidas.
                while len(vectors) < len(texts):
                    vectors.append(None)
                return vectors[: len(texts)]
            # Respuesta de un solo texto
            emb = result.get("embedding") if isinstance(result, dict) else None
            if isinstance(emb, list) and emb and len(texts) == 1:
                return [[float(x) for x in emb]]
    except Exception as exc:
        print(f"[embeddings] No se pudieron generar embeddings: {exc}")
    return [None] * len(texts)


def get_embedding(text: str) -> list[float] | None:
    """Compatible con el código anterior: un solo texto."""
    return get_embeddings([text])[0]
