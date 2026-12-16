# Base de datos

Aquí van los scripts SQL del proyecto.

## Archivos
- `001_init.sql`: crea la estructura inicial (usuarios, fuentes, documentos, búsqueda, chat e historial de actualizaciones).

## Cómo usarlo en Neon
1. Entra a https://console.neon.tech
2. Abre tu proyecto y entra a **SQL Editor**.
3. Pega el contenido de `db/001_init.sql`.
4. Ejecuta el script.
5. Copia la cadena de conexión (`DATABASE_URL`) y guárdala como variable de entorno del backend.

## Notas
- El script activa `pgvector`, que se usa para buscar información por similitud.
- La tabla `sources` guarda los enlaces oficiales y permite agregarlos, quitarlos o desactivarlos.
- Cada documento guarda su URL y fecha de obtención para saber de dónde salió la información.
