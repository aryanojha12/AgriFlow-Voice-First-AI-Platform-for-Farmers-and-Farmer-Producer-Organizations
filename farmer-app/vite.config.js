import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath } from 'node:url'

const shared = fileURLToPath(new URL('../shared', import.meta.url))
const api = { '/api': 'http://localhost:8000' } // same backend as the Manager App

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@shared': shared } },
  server: { port: 5173, strictPort: true, host: true, proxy: api, fs: { allow: ['..'] } },
  preview: { port: 4173, proxy: api },
})
