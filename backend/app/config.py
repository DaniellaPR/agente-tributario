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

    # IA (Cloudflare Workers AI) - se puede usar para comparar/entrenar, no para responder al usuario final
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_ai_model: str = "@cf/meta/llama-3.1-8b-instruct"
    cloudflare_embedding_model: str = "@cf/baai/bge-base-en-v1.5"

    # Modelo propio (Hugging Face Space con Qwen3)
    hf_space_url: str = ""  # ej: https://pauladan-agente-tributario-qwen3.hf.space
    hf_token: str = ""      # opcional; recomendado para ZeroGPU (usa tu cuota)

    # Ajustes
    max_context_chunks: int = 8
    request_timeout_ms: int = 30000
    max_ingest_pages_per_source: int = 20
    max_chunk_chars: int = 1800


settings = Settings()
