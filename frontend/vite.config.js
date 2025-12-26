import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5175,
    historyApiFallback: true,
    proxy: {
      '/auth': {
        target: 'http://localhost:8004',
        changeOrigin: true
      },
      '/projects': {
        target: 'http://localhost:8004',
        changeOrigin: true
      },
      '/conversations': {
        target: 'http://localhost:8004',
        changeOrigin: true
      },
      '/documents': {
        target: 'http://localhost:8004',
        changeOrigin: true
      },
      '/searchGpt': {
        target: 'http://localhost:8004',
        changeOrigin: true
      },
      '/index-jobs': {
        target: 'http://localhost:8004',
        changeOrigin: true
      },
      '/feedback': {
        target: 'http://localhost:8004',
        changeOrigin: true
      },
      '/chunks': {
        target: 'http://127.0.0.1:8004',
        changeOrigin: true
      },
      '/summary-reports': {
        target: 'http://localhost:8004',
        changeOrigin: true
      },
      '/reports': {
        target: 'http://localhost:8004',
        changeOrigin: true
      }
    }
  }
})
