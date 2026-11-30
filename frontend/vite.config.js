import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';

export default defineConfig({
  plugins: [vue()],
  base: '/assets/',
  build: { outDir: '../target/frontend', emptyOutDir: true, assetsDir: '.' },
  server: {
    proxy: Object.fromEntries(['/api', '/media'].map(path => [path, 'http://127.0.0.1:8080'])),
  },
  test: { environment: 'jsdom', setupFiles: ['./tests/setup.js'], clearMocks: true },
});
