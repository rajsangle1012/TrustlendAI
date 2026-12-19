import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
const proxy={'/assets/trustlend-intro.mp4':'http://127.0.0.1:8000','/api':'http://127.0.0.1:8000'}
export default defineConfig({server:{proxy},preview:{proxy},plugins:[react()]})
