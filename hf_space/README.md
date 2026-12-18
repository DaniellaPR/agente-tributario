---
title: Agente Tributario Qwen3
emoji: 🧾
colorFrom: blue
colorTo: green
sdk: gradio
sdk_version: 5.49.1
app_file: app.py
pinned: false
license: apache-2.0
short_description: Modelo propio para consultas tributarias con contexto RAG
---

# Agente Tributario (modelo propio)

Este Space usa **Qwen3-4B-Instruct-2507** (Apache 2.0) para responder preguntas tributarias.
No responde "por su cuenta": recibe el **contexto** que encontró el sistema (RAG) y responde solo con eso.

## Cómo usar
1. Escribe la pregunta.
2. Pega el contexto (fragmentos de SUNAT/MEF/SBS/etc.).
3. Pulsa "Submit".

## API
El endpoint se llama `responder` (nombre de `api_name` en `app.py`).
El backend puede llamarlo por API para reemplazar la respuesta directa de Cloudflare.
