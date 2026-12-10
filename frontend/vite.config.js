import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Carga variables VITE_* desde la raíz del monorepo (archivo .env centralizado).
export default defineConfig({
  envDir: '..',
  plugins: [react()],
})
