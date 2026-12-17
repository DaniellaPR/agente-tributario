import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.db import db_ping
from app.routers import calendar, chat, documents, ingest, sources, summary

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agente-tributario")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando API")
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)

# CORS cerrado: solo el frontend permitido
allowed_origins = [settings.frontend_url.rstrip("/")] if settings.frontend_url else []
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


def _error_headers(request: Request) -> dict[str, str]:
    """Asegura que el navegador pueda leer los mensajes de error."""
    origin = request.headers.get("origin", "")
    if origin and settings.frontend_url and origin.rstrip("/") == settings.frontend_url.rstrip("/"):
        return {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Vary": "Origin",
        }
    return {}


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    # Mensaje claro para usuario; detalle técnico en logs
    logger.warning("HTTP %s %s - %s", request.method, request.url.path, exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"message": str(exc.detail)},
        headers=_error_headers(request),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning("Validación fallida %s %s: %s", request.method, request.url.path, exc.errors())
    return JSONResponse(
        status_code=422,
        content={"message": "Hay un dato que no se pudo entender. Revisa la información e intenta otra vez."},
        headers=_error_headers(request),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    # Detalle técnico para soporte
    logger.exception("Error interno en %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"message": "Ocurrió un problema al procesar tu solicitud. Intenta de nuevo en un momento."},
        headers=_error_headers(request),
    )


@app.get("/health")
def health():
    db_ok = False
    db_error = None
    try:
        db_ok = db_ping()
    except Exception as exc:
        db_error = str(exc)
        logger.warning("Health check DB no disponible: %s", exc)

    return {
        "ok": True,
        "service": "agente-tributario-api",
        "database": "ok" if db_ok else "no_disponible",
        # detalle técnico útil para soporte/despliegue (no se muestra en la web)
        "database_detail": None if db_ok else "No se pudo conectar a la base de datos.",
    }


app.include_router(sources.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(ingest.router, prefix="/api")
app.include_router(documents.router, prefix="/api")
app.include_router(calendar.router, prefix="/api")
app.include_router(summary.router, prefix="/api")
