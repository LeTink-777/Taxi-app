import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
export default defineConfig({
  plugins: [react()],
  server: {
    allowedHosts: [
      'all',
      '.ngrok-free.app',
      '.ngrok-free.dev',
      'localhost',
    ],
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true,
      },
    },
  },
  build: {
    // Target Safari 14+ (Telegram Mini Apps require iOS 14+).
    // safari14 adds BigInt support required by mapbox-gl v3.
    target: ['safari14', 'chrome87', 'firefox78'],
    outDir: 'dist',
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks: {
          leaflet: ['leaflet', 'react-leaflet'],
          mapbox: ['mapbox-gl'],
        },
      },
    },
  },
});
