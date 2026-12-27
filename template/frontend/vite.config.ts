import { existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

import tailwindcss from '@tailwindcss/vite'
import { tanstackRouter } from '@tanstack/router-plugin/vite'
import react from '@vitejs/plugin-react'
import { loadEnv, type Plugin } from 'vite'
import { defineConfig } from 'vitest/config'

const DEFAULT_APP_NAME = 'overflowstack app'
const DEFAULT_API_PORT = 8000
const DEFAULT_WEB_PORT = 5173
const HOST = '127.0.0.1'

function readAppName(): string {
  const path = fileURLToPath(new URL('../app.json', import.meta.url))
  if (!existsSync(path)) {
    return DEFAULT_APP_NAME
  }
  const parsed: unknown = JSON.parse(readFileSync(path, 'utf8'))
  if (
    typeof parsed === 'object' &&
    parsed !== null &&
    'name' in parsed &&
    typeof parsed.name === 'string' &&
    parsed.name.trim() !== ''
  ) {
    return parsed.name
  }
  return DEFAULT_APP_NAME
}

function escapeHtml(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
}

function appTitle(name: string): Plugin {
  return {
    name: 'app-title',
    transformIndexHtml: (html) =>
      html.replaceAll('%APP_NAME%', escapeHtml(name)),
  }
}

const LOOKS_TYPES: Record<string, string> = {
  css: 'text/css',
  js: 'text/javascript',
  woff2: 'font/woff2',
}

function looksBar(): Plugin {
  const folder = fileURLToPath(new URL('.looks/bar', import.meta.url))
  return {
    name: 'looks-bar',
    apply: 'serve',
    configureServer: (server) => {
      server.middlewares.use('/@looks', (request, response, next) => {
        const [, name = '', kind = ''] =
          /^\/([\w-]+\.(css|js|woff2))$/.exec(request.url ?? '') ?? []
        if (name === '' || !existsSync(`${folder}/${name}`)) {
          next()
          return
        }
        response.setHeader('Content-Type', LOOKS_TYPES[kind] ?? '')
        response.setHeader('Cache-Control', 'no-store')
        response.end(readFileSync(`${folder}/${name}`))
      })
    },
    transformIndexHtml: () =>
      existsSync(`${folder}/options.json`)
        ? [
            {
              tag: 'link',
              attrs: { rel: 'stylesheet', href: '/@looks/looks.css' },
              injectTo: 'head',
            },
            {
              tag: 'script',
              attrs: { src: '/@looks/bar.js', defer: true },
              injectTo: 'body',
            },
          ]
        : [],
  }
}

function portFrom(
  env: Record<string, string>,
  name: string,
  fallback: number,
): number {
  const raw = env[name]
  if (raw === undefined || raw === '') {
    return fallback
  }
  const port = Number(raw)
  if (!Number.isInteger(port) || port <= 0) {
    throw new Error(`${name} must be a port number, got "${raw}"`)
  }
  return port
}

function addresses(mode: string) {
  const projectFolder = fileURLToPath(new URL('..', import.meta.url))
  const env = loadEnv(mode, projectFolder, ['API_PORT', 'WEB_PORT'])
  const apiPort = portFrom(env, 'API_PORT', DEFAULT_API_PORT)
  return {
    host: HOST,
    port: portFrom(env, 'WEB_PORT', DEFAULT_WEB_PORT),
    strictPort: true,
    proxy: {
      '/api': { target: `http://${HOST}:${apiPort}`, changeOrigin: true },
    },
  }
}

const appName = readAppName()

export default defineConfig(({ command, mode, isPreview }) => ({
  plugins: [
    tanstackRouter({
      target: 'react',
      autoCodeSplitting: mode !== 'test',
      enableRouteGeneration:
        command === 'serve' && mode !== 'test' && isPreview !== true,
    }),
    react(),
    tailwindcss(),
    appTitle(appName),
    looksBar(),
  ],
  define: { 'import.meta.env.VITE_APP_NAME': JSON.stringify(appName) },
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: addresses(mode),
  preview: addresses(mode),
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.{ts,tsx}'],
    setupFiles: ['src/test/setup.ts'],
    restoreMocks: true,
    coverage: {
      provider: 'v8',
      reporter: ['text-summary', 'lcov'],
      reportsDirectory: 'coverage',
      include: ['src/**/*.{ts,tsx}'],
      exclude: [
        'src/components/ui/**',
        'src/lib/api/schema.d.ts',
        'src/test/**',
        'src/**/*.test.{ts,tsx}',
        'src/main.tsx',
        'src/routeTree.gen.ts',
      ],
    },
  },
}))
