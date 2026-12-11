
import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react'

const Ctx = createContext(null)
export const useMealDraft = () => useContext(Ctx)

// Margen relativo del rango que calculó el servidor (kcal_min/kcal_max). Así el rango sigue siendo
// el del modelo aunque la persona cambie la porción. Sin rango del servidor se deriva de la confianza.
const margenServidor = (raw) => {
  const kcal = Number(raw.kcal)
  const max = Number(raw.kcal_max)
  return kcal > 0 && max > kcal ? (max - kcal) / kcal : null
}

export const newItem = (raw, origen = 'ia') => ({
  id: crypto.randomUUID(),
  itemId: origen === 'ia' ? raw.id ?? null : null,
  nombre: raw.nombre,
  alimento_id: raw.alimento_id ?? null,
  porcion_g: raw.porcion_g,
  kcal_100g: raw.kcal_100g,
  confianza: raw.confianza ?? null,
  fuente: raw.fuente ?? (origen === 'ia' ? 'estimado_ia' : 'usuario'),
  requiere_revision: Boolean(raw.requiereRevision ?? raw.requiere_revision),
  origen,
  original: {
    nombre: raw.nombre,
    porcion_g: Number(raw.porcion_g),
    kcal_100g: Number(raw.kcal_100g),
  },
  margen: origen === 'ia' ? margenServidor(raw) ?? 0.1 + (1 - (raw.confianza ?? 1)) * 0.4 : 0,
})

export function calc(it) {
  const kcal = Math.round((Number(it.porcion_g) || 0) * it.kcal_100g / 100)
  return {
    kcal,
    min: Math.round(kcal * (1 - it.margen)),
    max: Math.round(kcal * (1 + it.margen)),
  }
}

// El total es la suma redondeada a la decena y queda dentro de su rango.
export function totals(items) {
  const s = items.reduce((a, i) => {
    const c = calc(i)
    return { k: a.k + c.kcal, mn: a.mn + c.min, mx: a.mx + c.max }
  }, { k: 0, mn: 0, mx: 0 })

  const r = (n) => Math.round(n / 10) * 10
  const total = r(s.k)

  return {
    total,
    min: Math.min(r(s.mn), total),
    max: Math.max(r(s.mx), total),
  }
}

const empty = (origen = 'foto') => ({
  origen,
  comidaId: null,
  foto: null,
  fotoUrl: null,
  items: [],
  deletedItemIds: [],
  avisos: [],
})

export function MealDraftProvider({ children }) {
  const [d, setD] = useState(empty())
  const urlRef = useRef(null)

  const revoke = () => {
    if (urlRef.current) {
      URL.revokeObjectURL(urlRef.current)
      urlRef.current = null
    }
  }

  const reset = useCallback((origen = 'foto') => {
    revoke()
    setD(empty(origen))
  }, [])

  const setFoto = useCallback((f) => {
    revoke()
    urlRef.current = URL.createObjectURL(f)
    const u = urlRef.current
    setD((p) => ({ ...p, foto: f, fotoUrl: u }))
  }, [])

  // Registra los elementos del backend que se quitan del borrador.
const setItems = useCallback((nextItems) => {
  setD((p) => {
    const items = typeof nextItems === 'function'
      ? nextItems(p.items)
      : nextItems

    const actualizados = items.map((x) => {
      if (!x.itemId || !x.original) return x

      const modificado =
        x.nombre !== x.original.nombre ||
        Number(x.porcion_g) !== x.original.porcion_g ||
        Number(x.kcal_100g) !== x.original.kcal_100g

      return { ...x, modificado }
    })

    const idsActuales = new Set(
      actualizados.map((x) => x.itemId).filter(Boolean),
    )

    const eliminados = p.items
      .filter((x) => x.itemId && !idsActuales.has(x.itemId))
      .map((x) => x.itemId)

    return {
      ...p,
      items: actualizados,
      deletedItemIds: [...new Set([...p.deletedItemIds, ...eliminados])],
    }
  })
}, [])

  // Corrige el origen cuando se entra directo a una pantalla (sin pasar por Registrar).
  const setOrigen = useCallback((origen) => {
    setD((p) => ({ ...p, origen }))
  }, [])

  // Una comida nueva tiene sus propios elementos y eliminaciones.
  const setComidaId = useCallback((comidaId) => {
    setD((p) => ({
      ...p,
      comidaId,
      items: [],
      deletedItemIds: [],
    }))
  }, [])

  // Avisos que devuelve el servidor con la estimación (se muestran en la revisión).
  const setAvisos = useCallback((avisos) => {
    setD((p) => ({ ...p, avisos: Array.isArray(avisos) ? avisos : [] }))
  }, [])

  const value = useMemo(
    () => ({ ...d, reset, setFoto, setItems, setComidaId, setOrigen, setAvisos }),
    [d, reset, setFoto, setItems, setComidaId, setOrigen, setAvisos],
  )

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
