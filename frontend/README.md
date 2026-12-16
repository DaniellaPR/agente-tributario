# Frontend - Tax.IA

Web del asistente tributario peruano (Next.js + React + TypeScript).

## Pantallas
- Inicio con resumen, chat y accesos rápidos.
- Chat con respuestas y fuentes.
- Calculadora tributaria simple (referencial).
- Analizador de documentos (PDF, TXT, MD, CSV).
- Normativa y legislación (fuentes activas y actualización manual).
- Calendario tributario y recordatorios personales.
- Configuración de fuentes y sesión.

## Diseño
- Estilo SaaS limpio en morado/lavanda.
- Mascota original en SVG/HTML/CSS con estados (esperando, pensando, analizando, respondiendo, listo).
- Sonidos suaves opcionales.
- Responsive para escritorio, tablet y móvil.

## Variables
Ver `.env.example`. Todas son públicas (`NEXT_PUBLIC_*`), pero **no contienen secretos**.
Las claves privadas y conexiones van en el backend.

## Ejecutar
```bash
npm install
npm run dev
```

## Build
```bash
npm run build
```
