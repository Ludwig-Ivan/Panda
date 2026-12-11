// Tema de la interfaz: "claro", "oscuro" o sin elegir (sigue al sistema).
// La elección se guarda en localStorage y se aplica como <html data-tema="...">; el CSS la respeta
// gracias al plugin `panda-tema-manual` de vite.config.js. index.html la aplica antes de pintar.
const CLAVE = 'panda_tema'
const consulta = () => window.matchMedia?.('(prefers-color-scheme: dark)')

export const temaSistema = () => (consulta()?.matches ? 'oscuro' : 'claro')

export function temaGuardado() {
  try {
    const t = localStorage.getItem(CLAVE)
    return t === 'claro' || t === 'oscuro' ? t : null
  } catch {
    return null
  }
}

export const temaActual = () => temaGuardado() ?? temaSistema()

// Si el tema elegido es igual al del sistema se borra la elección, para volver a seguir al sistema.
export function elegirTema(tema) {
  const raiz = document.documentElement
  try {
    if (tema === temaSistema()) localStorage.removeItem(CLAVE)
    else localStorage.setItem(CLAVE, tema)
  } catch { /* sin almacenamiento: solo dura esta visita */ }
  // Igual al sistema: sin atributo (lo resuelve la media query). Distinto: se fuerza con el atributo.
  if (tema === temaSistema()) delete raiz.dataset.tema
  else raiz.dataset.tema = tema
  window.dispatchEvent(new Event('panda:tema'))
}

export function alSistemaCambiar(fn) {
  const c = consulta()
  c?.addEventListener('change', fn)
  return () => c?.removeEventListener('change', fn)
}
