import json
import os
from pathlib import Path

import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# Cloudflare (solo para comparar/entrenar, NO para responder al usuario final)
CF_ACCOUNT = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
CF_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
CF_MODEL = os.getenv("CLOUDFLARE_AI_MODEL", "@cf/meta/llama-3.1-8b-instruct").strip()

# Tu Space de Hugging Face (modelo propio)
HF_SPACE_URL = os.getenv("HF_SPACE_URL", "").strip().rstrip("/")
HF_TOKEN = os.getenv("HF_TOKEN", "").strip()

OUT = Path("comparaciones.jsonl")

# Ejemplos. Puedes agregar más preguntas y pegar el contexto real que devuelve tu RAG.
CASES = [
    {
        "pregunta": "¿Cuál es la tasa del IGV en Perú?",
        "contexto": "El IGV grava la venta de bienes y servicios. La tasa total es 18%. En 2026: 16% IGV + 2% IPM. Fuente: SUNAT (orientacion.sunat.gob.pe).",
    },
    {
        "pregunta": "Mi RUC termina en 4, ¿cuándo vence la declaración de noviembre 2026?",
        "contexto": "Cronograma de obligaciones mensuales 2026 (SUNAT). Periodo Nov-2026: RUC 0 = 17 Dic, 1 = 18 Dic, 2 y 3 = 21 Dic, 4 y 5 = 22 Dic, 6 y 7 = 23 Dic, 8 y 9 = 24 Dic, Buenos contribuyentes y UESP = 28 Dic.",
    },
]


def ask_cloudflare(question: str, context: str) -> str:
    if not (CF_ACCOUNT and CF_TOKEN and CF_MODEL):
        return "(Cloudflare no configurado)"
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT}/ai/run/{CF_MODEL}"
    headers = {"Authorization": f"Bearer {CF_TOKEN}"}
    prompt = f"""Responde solo con el contexto. No inventes datos.
CONTEXTO:
{context}
PREGUNTA:
{question}
RESPUESTA:"""
    payload = {
        "messages": [
            {"role": "system", "content": "Responde solo con base en el contexto. Copia fechas y números literal."},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": 500,
        "temperature": 0.1,
    }
    r = requests.post(url, headers=headers, json=payload, timeout=60)
    r.raise_for_status()
    data = r.json()
    return ((data.get("result") or {}).get("response") or "").strip()


def ask_hf_space(question: str, context: str) -> str:
    if not HF_SPACE_URL:
        return "(HF_SPACE_URL no configurado)"
    headers = {}
    if HF_TOKEN:
        # Opcional: usar token HF para más cuota ZeroGPU cuando el Space lo soporte.
        headers["X-HF-Authorization"] = f"Bearer {HF_TOKEN}"

    # Gradio 4/5: POST /call/{api_name} luego GET /call/{api_name}/{event_id}
    post = requests.post(
        f"{HF_SPACE_URL}/gradio_api/call/responder",
        headers=headers,
        json={"data": [question, context, 350, 0.1]},
        timeout=60,
    )
    post.raise_for_status()
    event_id = post.json()["event_id"]
    stream = requests.get(
        f"{HF_SPACE_URL}/gradio_api/call/responder/{event_id}",
        headers=headers,
        timeout=300,
        stream=True,
    )
    stream.raise_for_status()
    result = None
    event_name = None
    for line in stream.iter_lines(decode_unicode=True):
        if not line:
            continue
        if line.startswith("event:"):
            event_name = line.split(":", 1)[1].strip()
            continue
        if line.startswith("data:"):
            payload = line[5:].strip()
            try:
                data = json.loads(payload)
            except Exception:
                data = payload
            if event_name == "complete":
                result = data
            elif event_name == "error":
                return f"(error HF: {data})"
            elif event_name is None:
                # compatibilidad por si no llega el nombre del evento
                result = data

    if isinstance(result, list) and result:
        return str(result[0]).strip()
    if result is None:
        return "(sin respuesta del Space: puede estar en cola, dormido o sin cuota ZeroGPU)"
    return str(result)


def main():
    with OUT.open("w", encoding="utf-8") as f:
        for case in CASES:
            row = {
                "pregunta": case["pregunta"],
                "contexto": case["contexto"],
                "respuesta_cloudflare": ask_cloudflare(case["pregunta"], case["contexto"]),
                "respuesta_modelo_propio": ask_hf_space(case["pregunta"], case["contexto"]),
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print("OK:", case["pregunta"])
    print(f"Listo: {OUT.resolve()}")


if __name__ == "__main__":
    main()
