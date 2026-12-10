import { defineConfig } from 'vite';

// Backend Django ciblé par le proxy /api. Si le port 8000 est occupé sur la machine :
//   NAATAL_API_PROXY=http://127.0.0.1:8001 npm run dev
const apiTarget = process.env.NAATAL_API_PROXY || 'http://127.0.0.1:8000';

export default defineConfig({
  esbuild: {
    jsx: 'automatic',
  },
  server: {
    port: 3001,
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true,
      },
    },
  },
});
