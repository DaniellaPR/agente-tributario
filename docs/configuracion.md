# Configuración

Guía simple para preparar el proyecto en la nube.

## Regla de seguridad
- No subir claves ni archivos `.env` a GitHub.
- Las claves se guardan en los paneles de cada servicio.
- La conexión de base de datos (`DATABASE_URL`) solo va en variables de entorno del backend.

## Servicios en la nube
- GitHub: guarda el código.
- Neon: guarda la base de datos.
- Auth0: maneja el acceso de usuarios.
- Vercel: publica la web.
- Render: ejecuta la API.
- Cloudflare Workers AI: genera las respuestas del chat (API en la nube).

## Variables del frontend
Ver `frontend/.env.example`.
- `NEXT_PUBLIC_API_URL`: dirección de la API.
- `NEXT_PUBLIC_AUTH0_DOMAIN`: dominio de Auth0.
- `NEXT_PUBLIC_AUTH0_CLIENT_ID`: ID de la aplicación web en Auth0.
- `NEXT_PUBLIC_AUTH0_AUDIENCE`: identificador de la API en Auth0.
- `NEXT_PUBLIC_AUTH0_CALLBACK_URL`: URL de la web para volver después de iniciar sesión.

En desarrollo local, si `NEXT_PUBLIC_API_URL` está vacía, el frontend usa `http://localhost:8000`.
En producción, configura `NEXT_PUBLIC_API_URL` con la URL pública del backend en el panel del frontend
y vuelve a desplegarlo; Next.js incorpora las variables `NEXT_PUBLIC_*` durante la compilación.

## Variables del backend
Ver `backend/.env.example`.
- `PORT`: puerto del servidor.
- `FRONTEND_URL`: URL permitida de la web.
- `DATABASE_URL`: conexión a la base de datos.
- `AUTH0_DOMAIN`, `AUTH0_AUDIENCE`, `AUTH0_ISSUER_BASE_URL`: datos de Auth0.
- `CLOUDFLARE_ACCOUNT_ID`: ID de cuenta de Cloudflare.
- `CLOUDFLARE_API_TOKEN`: token de API de Cloudflare (solo en Render).
- `CLOUDFLARE_AI_MODEL`: modelo de texto a usar.
- `CLOUDFLARE_EMBEDDING_MODEL`: modelo de embeddings a usar.
- `MAX_CONTEXT_CHUNKS`: cantidad de fragmentos de contexto a usar.
- `REQUEST_TIMEOUT_MS`: tiempo máximo de espera.

## Mensajes para usuarios
- Los mensajes que ve el usuario deben ser claros y normales.
- Los detalles técnicos se guardan en registros internos para soporte.
