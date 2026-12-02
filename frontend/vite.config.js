import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// The frontend calls /api/...; in development Vite forwards those calls to the FastAPI server.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiTarget = env.VITE_API_PROXY || 'http://localhost:8000'
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: { '/api': { target: apiTarget, changeOrigin: true, secure: false } },
    },
  }
})
