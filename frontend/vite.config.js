import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Tema elegido por el usuario. Cada bloque `@media (prefers-color-scheme: dark)` se compila en dos:
//  - el original, que solo aplica si NO se forzó el modo claro (<html data-tema="claro">);
//  - una copia sin @media que aplica cuando se forzó el modo oscuro (<html data-tema="oscuro">).
// Así los CSS se siguen escribiendo con la media query normal y el botón de tema funciona en todos.
const RAIZ = ':root'
function prefijar(selector, raiz) {
  const s = selector.trim()
  return s.startsWith(RAIZ) ? raiz + s.slice(RAIZ.length) : `${raiz} ${s}`
}
function temaManual() {
  return {
    postcssPlugin: 'panda-tema-manual',
    AtRule: {
      media(at) {
        if (at.__tema || !/prefers-color-scheme:\s*dark/.test(at.params)) return
        at.__tema = true
        const forzadas = []
        at.walkRules((regla) => {
          if (regla.parent?.type === 'atrule' && /keyframes$/.test(regla.parent.name)) return
          const originales = regla.selectors
          regla.selectors = originales.map((s) => prefijar(s, ':root:not([data-tema="claro"])'))
          forzadas.push(regla.clone({ selectors: originales.map((s) => prefijar(s, ':root[data-tema="oscuro"]')) }))
        })
        at.after(forzadas)
      },
    },
  }
}
temaManual.postcss = true

// Carga variables VITE_* desde la raíz del monorepo (archivo .env centralizado).
export default defineConfig({
  envDir: '.',
  plugins: [react()],
  css: { postcss: { plugins: [temaManual()] } },
})
