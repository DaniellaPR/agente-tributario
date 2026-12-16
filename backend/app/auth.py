from functools import lru_cache
from typing import Any

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwt

from app.config import settings

bearer_scheme = HTTPBearer(auto_error=False)


class AuthError(HTTPException):
    def __init__(self, detail: str = "No se pudo validar tu sesión."):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )


def _get_issuer() -> str:
    issuer = settings.auth0_issuer_base_url.strip() or (
        f"https://{settings.auth0_domain.strip()}/" if settings.auth0_domain.strip() else ""
    )
    if not issuer:
        raise RuntimeError("Falta configurar AUTH0_DOMAIN o AUTH0_ISSUER_BASE_URL")
    return issuer if issuer.endswith("/") else issuer + "/"


@lru_cache(maxsize=1)
def _get_jwks() -> dict[str, Any]:
    issuer = _get_issuer()
    jwks_url = issuer + ".well-known/jwks.json"
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(jwks_url)
        resp.raise_for_status()
        return resp.json()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    if credentials is None or not credentials.credentials:
        raise AuthError("Necesitas iniciar sesión para continuar.")

    token = credentials.credentials
    if not settings.auth0_audience:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La autenticación no está configurada todavía.",
        )

    try:
        jwks = _get_jwks()
        issuer = _get_issuer()
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        key = next((k for k in jwks.get("keys", []) if k.get("kid") == kid), None)
        if not key:
            # refrescar JWKS una vez por si rotaron llaves
            _get_jwks.cache_clear()
            jwks = _get_jwks()
            key = next((k for k in jwks.get("keys", []) if k.get("kid") == kid), None)
        if not key:
            raise AuthError("Tu sesión no es válida. Inicia sesión otra vez.")

        payload = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=settings.auth0_audience,
            issuer=issuer,
        )
        return payload
    except HTTPException:
        raise
    except Exception as exc:
        # Detalle técnico para soporte en logs; mensaje claro para usuario
        print(f"[auth] Error validando token: {exc}")
        raise AuthError("Tu sesión venció o no es válida. Inicia sesión otra vez.")
