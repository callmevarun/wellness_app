import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

// Where Django listens while you develop
const DJANGO = 'http://localhost:8000'

// changeOrigin: false keeps the address bar's host on each forwarded request, so Django sees the browser and the API
// as the same site (exactly like production). With the default, Django's CSRF check rejects every POST.
const proxy = { '/api': { target: DJANGO, changeOrigin: false } }

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.svg', 'apple-touch-icon.png'],
      manifest: {
        name: 'wellness_app',
        short_name: 'wellness_app',
        description: 'Wellness coaching: doses, stock and progress in one place.',
        theme_color: '#2F6B0F',
        background_color: '#FAF8F2',
        display: 'standalone',
        start_url: '/',
        scope: '/',
        icons: [
          { src: 'pwa-192x192.png', sizes: '192x192', type: 'image/png' },
          { src: 'pwa-512x512.png', sizes: '512x512', type: 'image/png' },
          { src: 'pwa-512x512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // Never answer an API or admin address with the app's own page
        navigateFallbackDenylist: [/^\/api\//, /^\/admin\//],
      },
    }),
  ],
  server: { proxy },
  preview: { proxy },
})
