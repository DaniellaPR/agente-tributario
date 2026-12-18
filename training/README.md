# Comparar respuestas (Cloudflare vs modelo propio)

Este script sirve para el "truco" que pidió el jefe:
usar Cloudflare **solo como referencia** para mejorar el modelo propio.

Genera un archivo JSONL con:
- pregunta
- contexto
- respuesta_cloudflare
- respuesta_modelo_propio

## Uso local
1. Crea un entorno e instala dependencias:
   pip install requests python-dotenv
2. Crea un archivo .env (o exporta variables):
   CLOUDFLARE_ACCOUNT_ID=...
   CLOUDFLARE_API_TOKEN=...
   CLOUDFLARE_AI_MODEL=@cf/meta/llama-3.1-8b-instruct
   HF_SPACE_URL=https://USUARIO-agente-tributario.hf.space
3. Ejecuta:
   python compare_models.py

El resultado queda en `comparaciones.jsonl`.
Luego puedes subir este archivo a Kaggle para revisarlo o afinar el modelo.
