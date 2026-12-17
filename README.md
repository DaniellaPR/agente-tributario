# Tax.IA

Asistente web para responder consultas tributarias del Perú usando información de fuentes oficiales.

Link: https://agente-tributario-rose.vercel.app/

## Qué hace
- Responde preguntas sobre temas tributarios con lenguaje claro.
- Busca primero en las fuentes oficiales cargadas.
- Muestra la fuente y el enlace de donde salió la respuesta.
- Si no encuentra respaldo en las fuentes, lo dice y no inventa.

## Estructura del proyecto
- `frontend/` - Web (chat y administración de fuentes)
- `backend/` - API y lógica del agente
- `db/` - Scripts de base de datos
- `docs/` - Documentación simple del proyecto
- `.github/workflows/` - Revisiones automáticas del código

## Fuentes oficiales previstas (inicio)
- SUNAT: https://www.sunat.gob.pe/
- El Peruano: https://elperuano.pe/
- Congreso: https://www.congreso.gob.pe/
- Congreso (portal gob.pe): https://www.gob.pe/congreso-de-la-republica
- Tribunal Fiscal (MEF): https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es
- SBS: https://www.sbs.gob.pe/

## Configuración
- Las claves y datos sensibles van en variables de entorno, no en el código.
- En cada carpeta (`frontend` y `backend`) hay un archivo `.env.example` como guía.
- Nunca subir archivos `.env` al repositorio.

## Documentación
- [Cómo funciona](docs/como-funciona.md)
- [Configuración](docs/configuracion.md)
- [Fuentes](docs/fuentes.md)
- [Más adelante](docs/mas-adelante.md)
