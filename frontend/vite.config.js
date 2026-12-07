import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig(({ command }) => ({
  plugins: [vue()],
  base: command === 'build' ? '/assets/codsync_woocommerce/frontend/' : '/',
  build: {
    outDir: '../codsync_woocommerce/public/frontend',
    emptyOutDir: true,
    cssCodeSplit: false,
    rollupOptions: {
      input: 'src/main.js',
      output: {
        inlineDynamicImports: true,
        entryFileNames: 'app.js',
        assetFileNames: 'app[extname]',
      },
    },
  },
  server: {
    proxy: {
      '/api': {
        target: process.env.CODSYNC_FRAPPE_URL || 'http://codsync.localhost:8000',
        changeOrigin: true,
      },
    },
  },
}))
