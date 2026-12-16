import hashlib
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

from app.config import settings


def _clean_text(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join([line for line in lines if line]).strip()


def _chunk_text(text: str, max_chars: int = 1800, overlap: int = 200) -> list[str]:
    text = _clean_text(text)
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        # intentar cortar en salto de línea o espacio
        if end < len(text):
            nl = text.rfind("\n", start + max_chars // 2, end)
            sp = text.rfind(" ", start + max_chars // 2, end)
            cut = nl if nl != -1 else sp
            if cut != -1:
                end = cut
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _is_same_domain(base_url: str, target_url: str) -> bool:
    try:
        return urlparse(base_url).netloc == urlparse(target_url).netloc
    except Exception:
        return False


def _extract_html(content: str, page_url: str) -> dict[str, Any]:
    soup = BeautifulSoup(content, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "iframe", "header", "footer", "nav"]):
        tag.decompose()
    title = soup.title.get_text(" ", strip=True) if soup.title else None
    text = soup.get_text("\n", strip=True)
    text = _clean_text(text)

    links: list[str] = []
    for a in soup.find_all("a", href=True):
        href = a.get("href", "").strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        full = urljoin(page_url, href)
        if full.startswith("http") and _is_same_domain(page_url, full):
            links.append(full.split("#")[0])
    # únicos, conservando orden
    seen = set()
    unique_links = []
    for link in links:
        if link not in seen:
            seen.add(link)
            unique_links.append(link)
    return {"title": title, "text": text, "links": unique_links[:30]}


def _extract_pdf(content: bytes) -> dict[str, Any]:
    from io import BytesIO

    reader = PdfReader(BytesIO(content))
    pages = []
    for page in reader.pages[:40]:  # límite seguro
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    text = _clean_text("\n".join(pages))
    title = None
    try:
        meta = reader.metadata or {}
        title = meta.get("/Title") or meta.get("title")
    except Exception:
        title = None
    return {"title": title, "text": text, "links": []}


def fetch_source_documents(source_url: str, max_pages: int | None = None) -> list[dict[str, Any]]:
    """Descarga la página principal de la fuente y algunos enlaces internos del mismo dominio."""
    max_pages = max_pages or settings.max_ingest_pages_per_source
    timeout = httpx.Timeout(settings.request_timeout_ms / 1000)
    headers = {"User-Agent": "AgenteTributarioBot/1.0 (+fuentes oficiales; uso informativo)"}

    visited: set[str] = set()
    queue: list[str] = [source_url]
    documents: list[dict[str, Any]] = []

    with httpx.Client(timeout=timeout, headers=headers, follow_redirects=True) as client:
        while queue and len(visited) < max_pages:
            url = queue.pop(0)
            if url in visited:
                continue
            visited.add(url)
            try:
                resp = client.get(url)
                resp.raise_for_status()
            except Exception as exc:
                documents.append({"url": url, "error": str(exc)})
                continue

            content_type = resp.headers.get("content-type", "").lower()
            fetched_at = datetime.now(timezone.utc)

            if "application/pdf" in content_type or url.lower().endswith(".pdf"):
                extracted = _extract_pdf(resp.content)
                doc_type = "pdf"
            elif "text/html" in content_type or "application/xhtml" in content_type or content_type == "":
                extracted = _extract_html(resp.text, url)
                doc_type = "html"
                # agregar enlaces internos a la cola (solo desde la primera página para mantenerlo simple)
                if len(visited) == 1:
                    for link in extracted.get("links", []):
                        if link not in visited and link not in queue:
                            queue.append(link)
            else:
                # otros tipos: intentar como texto
                try:
                    text = _clean_text(resp.text)
                except Exception:
                    text = ""
                extracted = {"title": None, "text": text, "links": []}
                doc_type = "texto"

            text = (extracted.get("text") or "").strip()
            if len(text) < 120:
                # contenido muy corto, no sirve para responder
                continue

            documents.append(
                {
                    "url": url,
                    "title": extracted.get("title") or url,
                    "content_type": doc_type,
                    "content_text": text,
                    "content_hash": _hash_text(text),
                    "fetched_at": fetched_at,
                    "error": None,
                }
            )

    return [d for d in documents if not d.get("error") and d.get("content_text")]


def build_chunks_for_document(text: str) -> list[dict[str, Any]]:
    parts = _chunk_text(text, max_chars=settings.max_chunk_chars)
    return [
        {
            "chunk_index": i,
            "content": part,
            "content_hash": _hash_text(part),
            "token_count": max(1, len(part) // 4),
        }
        for i, part in enumerate(parts)
    ]


def get_embedding(text: str) -> list[float] | None:
    """Obtiene embedding desde Ollama. Si no está disponible, devuelve None."""
    base = (settings.ollama_base_url or "").rstrip("/")
    if not base:
        return None
    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(
                f"{base}/api/embeddings",
                json={"model": settings.ollama_embed_model, "prompt": text[:4000]},
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            emb = data.get("embedding")
            if isinstance(emb, list) and emb:
                return emb
    except Exception:
        return None
    return None
