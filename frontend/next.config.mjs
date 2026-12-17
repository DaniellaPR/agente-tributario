/** @type {import('next').NextConfig} */

// La web y la API se ven como un solo sitio: el navegador solo habla con este dominio
// y Next.js reenvía las llamadas al servicio. Así evitamos bloqueos entre dominios.
const backend = (process.env.NEXT_PUBLIC_API_URL || "https://agente-tributario-gbih.onrender.com").replace(/\/$/, "");

const nextConfig = {
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${backend}/api/:path*` },
      { source: "/health", destination: `${backend}/health` },
    ];
  },
};

export default nextConfig;
