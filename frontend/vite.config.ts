import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import packageInfo from './package.json'
export default defineConfig({ plugins: [vue()], define: { __LUCEA_GUI_VERSION__: JSON.stringify(packageInfo.version) }, build: { license: true }, server: { proxy: { '/api': 'http://127.0.0.1:8080' } } })
