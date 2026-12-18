# Dataset para comparación / ajuste (ejemplo)

Este archivo tiene el formato que puedes subir a Kaggle.
- `pregunta`: lo que pregunta el usuario
- `contexto`: lo que recuperó el RAG (solo evidencia)
- `respuesta_referencia`: respuesta buena (puede venir de Cloudflare como "maestro")

La idea NO es usar Cloudflare en producción, sino usarlo para generar ejemplos y mejorar el modelo propio.
