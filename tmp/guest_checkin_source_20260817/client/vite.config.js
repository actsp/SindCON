import basicSsl from '@vitejs/plugin-basic-ssl';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const lifecycleEvent = process.env.npm_lifecycle_event ?? '';
const useHttps = lifecycleEvent.includes('https') || lifecycleEvent === 'dev:portaria';
const cacheDir = lifecycleEvent.includes('portaria')
  ? 'node_modules/.vite-portaria'
  : lifecycleEvent.includes('cadastro')
    ? 'node_modules/.vite-cadastro'
    : 'node_modules/.vite';

export default defineConfig({
  cacheDir,
  plugins: [react(), ...(useHttps ? [basicSsl()] : [])],
  server: {
    host: '0.0.0.0',
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:4000',
        changeOrigin: true,
      },
    },
  },
});
