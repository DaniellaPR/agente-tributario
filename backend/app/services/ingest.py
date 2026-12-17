import hashlib
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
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
        # intentar cortar en salto de linea o espacio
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


def _site_key(netloc: str) -> str:
    parts = (netloc or "").lower().split(".")
    # Para dominios tipo *.gob.pe usamos los últimos 3 (sunat.gob.pe, mef.gob.pe).
    if len(parts) >= 3 and parts[-2:] == ["gob", "pe"]:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else netloc.lower()


def _is_same_domain(base_url: str, target_url: str) -> bool:
    try:
        base = urlparse(base_url).netloc
        target = urlparse(target_url).netloc
        return _site_key(base) == _site_key(target)
    except Exception:
        return False


def _is_useful_link(url: str) -> bool:
    """Filtra enlaces que casi nunca sirven para responder consultas."""
    low = url.lower()
    blocked_ext = (
        ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico", ".css", ".js",
        ".woff", ".woff2", ".ttf", ".zip", ".rar", ".mp4", ".mp3",
    )
    if low.endswith(blocked_ext):
        return False
    blocked_words = (
        "/login", "intranet", "facebook.com", "twitter.com", "youtube.com",
        "instagram.com", "linkedin.com", "whatsapp.com",
    )
    return not any(word in low for word in blocked_words)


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
        full = urljoin(page_url, href).split("#")[0]
        if full.startswith("http") and _is_same_domain(page_url, full) and _is_useful_link(full):
            links.append(full)
    # únicos, conservando orden
    seen: set[str] = set()
    unique_links: list[str] = []
    for link in links:
        if link not in seen:
            seen.add(link)
            unique_links.append(link)
    return {"title": title, "text": text, "links": unique_links[:40]}


def _extract_pdf(content: bytes) -> dict[str, Any]:
    from io import BytesIO

    reader = PdfReader(BytesIO(content))
    pages = []
    for page in reader.pages[:40]:  # limite seguro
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


def _document_from_response(resp: httpx.Response, url: str) -> dict[str, Any] | None:
    """Convierte una respuesta HTTP en documento listo para guardar."""
    content_type = resp.headers.get("content-type", "").lower()
    fetched_at = datetime.now(timezone.utc)

    if "application/pdf" in content_type or url.lower().endswith(".pdf"):
        extracted = _extract_pdf(resp.content)
        doc_type = "pdf"
        links: list[str] = []
    elif "text/html" in content_type or "application/xhtml" in content_type or content_type == "":
        extracted = _extract_html(resp.text, url)
        doc_type = "html"
        links = extracted.get("links", [])
    else:
        try:
            text = _clean_text(resp.text)
        except Exception:
            text = ""
        extracted = {"title": None, "text": text}
        doc_type = "texto"
        links = []

    text = (extracted.get("text") or "").strip()
    if len(text) < 120:
        return None

    return {
        "url": url,
        "title": extracted.get("title") or url,
        "content_type": doc_type,
        "content_text": text,
        "content_hash": _hash_text(text),
        "fetched_at": fetched_at,
        "links": links,
    }


def _download(client: httpx.Client, url: str) -> dict[str, Any] | None:
    try:
        resp = client.get(url)
        resp.raise_for_status()
        return _document_from_response(resp, url)
    except Exception as exc:
        print(f"[ingest] No se pudo leer {url}: {str(exc)[:200]}")
        return None


EXTRA_SEED_URLS: dict[str, list[str]] = {
    "sunat.gob.pe": [
        "https://orientacion.sunat.gob.pe/3053-concepto-tasa-y-operaciones-gravadas-igv-empresas",
        "https://orientacion.sunat.gob.pe/impuesto-general-las-ventas-igv-empresas",
        "https://www.gob.pe/7910-impuesto-general-a-las-ventas-igv",
        "https://e-consulta.sunat.gob.pe/cl-at-ittipcam/tcS01Alias",
    ],
    "mef.gob.pe": [
        "https://www.mef.gob.pe/es/?option=com_content&view=section&id=31&Itemid=101080&lang=es",
    ],
}


def _extra_urls_for(source_url: str) -> list[str]:
    try:
        key = _site_key(urlparse(source_url).netloc)
    except Exception:
        return []
    return EXTRA_SEED_URLS.get(key, [])


def fetch_source_documents(source_url: str, max_pages: int | None = None) -> list[dict[str, Any]]:
    """Descarga la pagina principal y varios enlaces internos en paralelo."""
    max_pages = max_pages or settings.max_ingest_pages_per_source
    timeout = httpx.Timeout(settings.request_timeout_ms / 1000)
    headers = {"User-Agent": "AgenteTributarioBot/1.0 (+fuentes oficiales; uso informativo)"}

    documents: list[dict[str, Any]] = []
    with httpx.Client(timeout=timeout, headers=headers, follow_redirects=True) as client:
        # La pagina principal siempre va primero: de ahí salen los enlaces.
        try:
            resp = client.get(source_url)
            resp.raise_for_status()
        except Exception as exc:
            print(f"[ingest] No se pudo abrir {source_url}: {str(exc)[:200]}")
            return []

        homepage = _document_from_response(resp, source_url)
        if homepage:
            documents.append(homepage)

        urls: list[str] = []
        seen = {source_url}
        # Semillas conocidas para páginas útiles que no siempre aparecen en la portada.
        for link in _extra_urls_for(source_url):
            if link not in seen:
                seen.add(link)
                urls.append(link)
        for link in homepage.get("links", []) if homepage else []:
            if link not in seen:
                seen.add(link)
                urls.append(link)
        urls = urls[: max(0, max_pages - 1)]

        # Descargas en paralelo: antes era una por una y tardaba demasiado.
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = [pool.submit(_download, client, url) for url in urls]
            for future in as_completed(futures):
                doc = future.result()
                if doc:
                    documents.append(doc)

    return [
        {k: v for k, v in doc.items() if k != "links"}
        for doc in documents
    ]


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
