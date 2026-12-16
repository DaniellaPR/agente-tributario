from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Servidor
    app_name: str = "Agente tributario"
    port: int = 8000
    node_env: str = "production"
    frontend_url: str = "http://localhost:3000"

    # Base de datos
    database_url: str = ""

    # Auth0
    auth0_domain: str = ""
    auth0_audience: str = ""
    auth0_issuer_base_url: str = ""

    # Modelo (Ollama / Qwen3)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:8b"
    ollama_embed_model: str = "nomic-embed-text"

    # Ajustes
    max_context_chunks: int = 6
    request_timeout_ms: int = 30000
    max_ingest_pages_per_source: int = 12
    max_chunk_chars: int = 1800


settings = Settings()
