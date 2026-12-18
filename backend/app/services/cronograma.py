"""Extracción determinística del cronograma mensual de vencimientos de SUNAT."""

import re
from typing import Any

MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}
ABBREVIATIONS = {
    1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
    7: "Jul", 8: "Ago", 9: "Set", 10: "Oct", 11: "Nov", 12: "Dic",
}
DIGIT_TO_COLUMN = {0: 0, 1: 1, 2: 2, 3: 2, 4: 3, 5: 3, 6: 4, 7: 4, 8: 5, 9: 5}
COLUMN_LABELS = ["0", "1", "2 y 3", "4 y 5", "6 y 7", "8 y 9", "Buenos contribuyentes y UESP"]

DATE_RE = re.compile(r"\b(\d{1,2})\s+(Ene|Feb|Mar|Abr|May|Jun|Jul|Ago|Set|Oct|Nov|Dic)(?:\s+(20\d{2}))?", re.I)
ROW_RE = re.compile(r"\b(Ene|Feb|Mar|Abr|May|Jun|Jul|Ago|Set|Oct|Nov|Dic)[\s-]*(20\d{2})\b", re.I)


def _question_data(question: str) -> tuple[int | None, int | None, int | None]:
    low = question.lower()
    month = next((number for name, number in MONTHS.items() if name in low), None)
    year_match = re.search(r"\b(20\d{2})\b", low)
    year = int(year_match.group(1)) if year_match else None
    digit = None
    patterns = [
        r"(?:último\s+(?:dígito|numero|número)\s+(?:del\s+)?ruc|(?:el\s+)?ruc)\s*(?:termina(?:do)?\s+en|termina\s+en|es|de)\s*(\d)",
        r"(?:dígito|digito)\s*(\d)",
        r"\b(?:termina|terminado)\s+en\s*(\d)",
        r"\b(?:es|seria|sería)\s*(\d)\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, low)
        if match:
            digit = int(match.group(1))
            break
    # Seguimiento corto: el usuario respondió solo con el dígito ("4").
    if digit is None:
        plain = low.strip().rstrip(".!")
        if re.fullmatch(r"\d", plain):
            digit = int(plain)
    return month, year, digit


def _parse_row(content: str, month: int, year: int) -> list[dict[str, Any]] | None:
    match = None
    for candidate in ROW_RE.finditer(content):
        token_month = candidate.group(1).capitalize()
        token_year = int(candidate.group(2))
        if token_month == ABBREVIATIONS[month] and token_year == year:
            match = candidate
            break
    if not match:
        return None

    tail = content[match.end():]
    next_row = ROW_RE.search(tail)
    if next_row:
        tail = tail[: next_row.start()]

    dates = DATE_RE.findall(tail[:2000])
    if len(dates) < 7:
        return None

    result = []
    for day, abbr, explicit_year in dates[:7]:
        month_number = {v.lower(): k for k, v in ABBREVIATIONS.items()}[abbr.lower()]
        resolved_year = int(explicit_year) if explicit_year else year
        if not explicit_year and month_number < month:
            resolved_year += 1
        result.append({
            "day": int(day),
            "month": month_number,
            "year": resolved_year,
            "label": f"{int(day)} de {list(MONTHS)[month_number - 1]} de {resolved_year}",
        })
    return result


def _build_answer(question: str, month: int, year: int, digit: int | None, dates: list[dict[str, Any]]) -> str:
    month_name = list(MONTHS)[month - 1]
    header = f"Según el Cronograma de Obligaciones Mensuales de SUNAT para {year}, el vencimiento de {month_name} {year}"
    if digit is None:
        parts = [f"{label}: {date['label']}" for label, date in zip(COLUMN_LABELS, dates)]
        return header + " es:\n- " + "\n- ".join(parts) + "\n\n¿Cuál es el último dígito de tu RUC?"
    date = dates[DIGIT_TO_COLUMN[digit]]
    return (
        f"{header} para los RUC que terminan en {digit} "
        f"({COLUMN_LABELS[DIGIT_TO_COLUMN[digit]]}) es el {date['label']}."
    )


def resolve_cronograma(question: str, chunks: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Devuelve una respuesta exacta cuando la pregunta es sobre vencimientos por RUC."""
    low = question.lower()
    domain_words = ("declarar", "declaración", "vencimiento", "presentar", "cronograma", "obligación", "compras", "ventas")
    if not any(word in low for word in domain_words):
        return None

    month, year, digit = _question_data(question)
    if month is None or year is None:
        return None

    # 1) Intentar chunk por chunk.
    for chunk in chunks:
        content = chunk.get("content") or ""
        dates = _parse_row(content, month, year)
        if not dates:
            continue
        return {
            "answer": _build_answer(question, month, year, digit, dates),
            "chunk": chunk,
            "source_url": chunk.get("document_url") or chunk.get("source_url"),
            "source_name": chunk.get("source_name"),
        }

    # 2) Si la fila quedó partida entre chunks, probar con el texto combinado.
    combined = "\n".join((c.get("content") or "") for c in chunks)
    dates = _parse_row(combined, month, year)
    if dates:
        # usar el chunk del cronograma si existe, si no el primero
        chosen = next(
            (c for c in chunks if "cronograma" in ((c.get("document_title") or "").lower() + (c.get("document_url") or "").lower())),
            chunks[0] if chunks else {},
        )
        return {
            "answer": _build_answer(question, month, year, digit, dates),
            "chunk": chosen,
            "source_url": chosen.get("document_url") or chosen.get("source_url"),
            "source_name": chosen.get("source_name"),
        }

    print(f"[chat] cronograma no resuelto por regla (mes={month}, año={year}, digito={digit}, chunks={len(chunks)})")
    return None
