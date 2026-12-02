import {enterprisePalette,themeBootstrap} from '../../packages/shared/theme/palette-plugin.ts'
import {defineConfig} from 'vite'
import vue from '@vitejs/plugin-vue'
import {fileURLToPath} from 'node:url'
export default defineConfig({
  css: {postcss: {plugins: [enterprisePalette()]}},root:fileURLToPath(new URL('.',import.meta.url)),base:process.env.VITE_ASSISTANT_MOBILE_BASE||'/m/',plugins:[vue(),themeBootstrap()],cacheDir:fileURLToPath(new URL('../../node_modules/.vite-assistant-mobile',import.meta.url)),server:{host:'127.0.0.1',port:15180,strictPort:true,proxy:{'/api':'http://127.0.0.1:18080'}},build:{outDir:'../../dist/assistant-mobile',emptyOutDir:true}})
