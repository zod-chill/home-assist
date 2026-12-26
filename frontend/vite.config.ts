import react from '@vitejs/plugin-react'
import { defineConfig, type UserConfig } from 'vite'
import type { InlineConfig } from 'vitest/node'

// https://vite.dev/config/
// Vitest 3 reads its options from the `test` key of the Vite config
// (`vitest` re-declares `UserConfig.test` as `InlineConfig`), so the object
// is typed as Vite's `UserConfig` intersected with `{ test: InlineConfig }`
// to keep `defineConfig` from Vite while accepting the test options.
const config: UserConfig & { test: InlineConfig } = {
  plugins: [react()],
  server: {
    proxy: {
      // The backend serves the API at /api/v1 (see backend/app/main.py).
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
  },
}

export default defineConfig(config)
