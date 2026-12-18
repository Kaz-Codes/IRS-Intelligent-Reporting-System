import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'

const DEV_API_BASE_URL = 'http://127.0.0.1:8000'

const REQUIRED_FOR_BUILD = ['VITE_API_BASE_URL', 'VITE_CHATBOT_API_BASE_URL']

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')

  if (command === 'build') {
    const missing = REQUIRED_FOR_BUILD.filter((name) => env[name] === undefined)
    if (missing.length) {
      throw new Error(
        `Build stopped: ${missing.join(' and ')} not set. ` +
          'Set it in .env.production (copy .env.production.example) or in the environment.',
      )
    }
  }

  if (command === 'serve' && env.VITE_API_BASE_URL === undefined) {
    process.env.VITE_API_BASE_URL = DEV_API_BASE_URL
  }

  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, './src'),
      },
    },
    server: {
      port: 5173,
      host: true,
    },
  }
})
