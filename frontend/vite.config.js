import fs from 'node:fs';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// HU-37: el frontend y la API usan el mismo certificado (backend/certs). La API solo acepta HTTPS.
const cert = new URL('../backend/certs/biorescate-cert.pem', import.meta.url);
const key = new URL('../backend/certs/biorescate-key.pem', import.meta.url);
const hasCert = fs.existsSync(cert) && fs.existsSync(key);
// NO_HTTPS=1 sirve solo esta página por HTTP (por ejemplo, en un navegador que no acepta el certificado
// autofirmado); el tramo hacia la API sigue cifrado.
const pageHttps = hasCert && !process.env.NO_HTTPS;

export default defineConfig({
  plugins: [react()],
  server: {
    port: Number(process.env.PORT) || 5173,
    https: pageHttps ? { cert: fs.readFileSync(cert), key: fs.readFileSync(key), minVersion: 'TLSv1.3' } : undefined,
    proxy: {
      '/api': {
        target: 'https://127.0.0.1:8000',
        changeOrigin: true,
        secure: false, // certificado autofirmado de desarrollo
      },
    },
  },
});
