from typing import Any

from app.services.ingest import _clean_text, _hash_text


def extract_text_from_upload(filename: str, content: bytes) -> dict[str, Any]:
    name = (filename or "documento").lower()
    if name.endswith(".pdf"):
        from io import BytesIO
        from pypdf import PdfReader

        reader = PdfReader(BytesIO(content))
        pages = []
        for page in reader.pages[:60]:
            try:
                pages.append(page.extract_text() or "")
            except Exception:
                pages.append("")
        text = _clean_text("\n".join(pages))
        return {"title": filename, "content_type": "pdf", "content_text": text, "content_hash": _hash_text(text)}

    # txt / md / csv fallback
    try:
        text = content.decode("utf-8")
    except Exception:
        text = content.decode("latin-1", errors="ignore")
    text = _clean_text(text)
    return {"title": filename, "content_type": "texto", "content_text": text, "content_hash": _hash_text(text)}
