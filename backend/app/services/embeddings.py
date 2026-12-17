from typing import Any

import httpx

from app.config import settings


def get_embedding(text: str) -> list[float] | None:
    """Obtiene embedding desde Cloudflare Workers AI. Si no está disponible, devuelve None."""
    account_id = (settings.cloudflare_account_id or "").strip()
    token = (settings.cloudflare_api_token or "").strip()
    model = (settings.cloudflare_embedding_model or "").strip()
    if not (account_id and token and model):
        return None

    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"text": [text[:4000]]}

    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                return None
            data = resp.json()
            result = data.get("result") or {}
            shape = result.get("shape")
            data_arr = result.get("data")
            # formato común: {"result":{"shape":[1,768],"data":[[...]]}}
            if isinstance(data_arr, list) and data_arr:
                first = data_arr[0]
                if isinstance(first, list) and first:
                    return [float(x) for x in first]
            # formato alternativo
            emb = result.get("embedding")
            if isinstance(emb, list) and emb:
                return [float(x) for x in emb]
    except Exception:
        return None
    return None
