import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    // Allow importing the boundaries GeoJSON from ../data.
    fs: { allow: ['..'] },
    // Forward /api to FastAPI, so the API needs no CORS setup.
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
