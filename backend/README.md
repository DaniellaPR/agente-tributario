# Backend

API de Tax.IA (Python + FastAPI).

## Qué hace por ahora
- `GET /health`: verifica que la API responde y si la base de datos está disponible.
- `POST /api/chat`: recibe preguntas (requiere sesión). Responde con base en información guardada; si no hay evidencia, no inventa.
- `GET/POST/PATCH /api/sources`: administra fuentes (requiere sesión).
- `POST /api/sources/{id}/refresh`: actualiza una fuente.
- `POST /api/documents/upload`: sube documentos (PDF/TXT/MD/CSV) para consultarlos.

## Configuración
1. Copia `.env.example` a `.env` (solo en tu entorno, no en GitHub).
2. Completa las variables (base de datos, Auth0, URL del frontend, Cloudflare).
3. Instala dependencias:
   ```bash
   pip install -r requirements.txt
   ```
4. Ejecuta:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

## Notas
- Las rutas `/api/*` piden token de Auth0.
- Los detalles técnicos se registran en logs del servidor; al usuario se le muestran mensajes claros.
- La IA se conecta por API (Cloudflare Workers AI) usando `CLOUDFLARE_ACCOUNT_ID` y `CLOUDFLARE_API_TOKEN`.
