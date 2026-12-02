import {enterprisePalette,themeBootstrap} from '../../packages/shared/theme/palette-plugin.ts'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'node:url'

export default defineConfig({
  css: {postcss: {plugins: [enterprisePalette()]}},
  root: fileURLToPath(new URL('.', import.meta.url)),
  base: '/m/',
  plugins: [vue(),themeBootstrap()],
  cacheDir: fileURLToPath(new URL('../../node_modules/.vite-mobile', import.meta.url)),
  server: { host: '127.0.0.1', port: 15175, strictPort: true, proxy: { '/api': 'http://127.0.0.1:18080' } },
  worker: {format:'es'},
  build: { outDir: '../../dist/mobile', emptyOutDir: true },
})
