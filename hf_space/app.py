import os

import gradio as gr
import spaces
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_ID = os.getenv("MODEL_ID", "Qwen/Qwen3-4B-Instruct-2507")

# Se carga en CPU. ZeroGPU presta la GPU solo durante la llamada.
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    torch_dtype="auto",
    device_map="cpu",
)


@spaces.GPU(duration=60)
def responder(pregunta, contexto="", max_tokens=350, temperature=0.1):
    """Genera una respuesta usando solo el contexto recibido."""
    pregunta = (pregunta or "").strip()
    contexto = (contexto or "").strip()
    if not pregunta:
        return "Escribe una pregunta."

    # Recorte defensivo: menos tokens = menos tiempo de GPU/cuota.
    max_context_chars = 6000
    if len(contexto) > max_context_chars:
        contexto = contexto[:max_context_chars] + "\n[... contexto recortado ...]"

    system = (
        "Eres un asistente tributario para Perú. "
        "Responde solo con base en el contexto entregado. "
        "No inventes datos, fechas, montos ni normas. "
        "Si el contexto no alcanza, dilo con claridad. "
        "Copia fechas y números exactamente como aparecen en el contexto. "
        "Responde en español, claro y directo."
    )

    user = f"""CONTEXTO:
{contexto if contexto else "(sin contexto)"}

PREGUNTA:
{pregunta}

RESPUESTA:"""

    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]

    text = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    inputs = tokenizer([text], return_tensors="pt").to(device)

    max_new_tokens = min(max(int(max_tokens), 64), 500)
    do_sample = float(temperature) > 0

    with torch.no_grad():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            temperature=float(temperature) if do_sample else None,
            do_sample=do_sample,
        )

    generated = output_ids[0][inputs["input_ids"].shape[-1]:]
    return tokenizer.decode(generated, skip_special_tokens=True).strip()


demo = gr.Interface(
    fn=responder,
    inputs=[
        gr.Textbox(label="Pregunta", lines=2),
        gr.Textbox(label="Contexto (lo que encontró el RAG)", lines=12),
        gr.Slider(64, 500, value=350, step=32, label="Máximo de tokens"),
        gr.Slider(0.0, 1.0, value=0.1, step=0.05, label="Temperature"),
    ],
    outputs=gr.Textbox(label="Respuesta", lines=10),
    title="Agente Tributario - Modelo propio (Qwen3 4B)",
    description=(
        "Modelo propio (Qwen3 4B, licencia Apache 2.0). "
        "Responde usando el contexto que le entrega el sistema."
    ),
    examples=[
        ["¿Cuál es la tasa del IGV en Perú?", "El IGV grava la venta de bienes y servicios. La tasa es 18% (IGV 16% + IPM 2%). Fuente: SUNAT."],
        ["Mi RUC termina en 4, ¿cuándo vence la declaración de noviembre 2026?", "Cronograma SUNAT 2026. Nov-2026: 0=17 Dic, 1=18 Dic, 2 y 3=21 Dic, 4 y 5=22 Dic, 6 y 7=23 Dic, 8 y 9=24 Dic."],
    ],
    api_name="responder",
)

if __name__ == "__main__":
    demo.launch()
