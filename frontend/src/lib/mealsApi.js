
import { send } from './api.js'

function generarIdempotencyKey() {
  return crypto.randomUUID()
}

const norm = (s = '') =>
  s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')

const notFound = () =>
  Object.assign(new Error('No encontrada'), { status: 404 })

const esAbsoluta = (url) => /^https?:\/\//i.test(url)

// Django ya devuelve la ruta completa (/api/v1/...). Solo hace falta anteponer el origen
// cuando VITE_API_URL es absoluta; con una base relativa (/api/v1) `new URL` lanza «Invalid URL».
const apiUrl = (path) => {
  const base = import.meta.env.VITE_API_URL
  if (esAbsoluta(path) || !base || !esAbsoluta(base)) return path
  return new URL(path, base).href
}

// Convierte los elementos que devuelve Django al formato del frontend.
function normalizeItem(item) {
  const porcion = Number(item.porcionG ?? item.porcion_g ?? 0)
  const kcal = Number(item.kcal ?? 0)

  return {
    ...item,
    id: item.id,
    itemId: item.id,
    nombre: item.nombre,
    alimento_id: item.alimentoId ?? item.alimento_id ?? null,
    porcion_g: porcion,
    kcal_100g: porcion > 0
      ? Number(((kcal / porcion) * 100).toFixed(2))
      : 0,
    kcal_min: Number(item.kcalMin ?? item.kcal_min ?? kcal),
    kcal_max: Number(item.kcalMax ?? item.kcal_max ?? kcal),
    confianza: item.confianza ?? null,
    origen: item.origen,
    fuente: item.fuenteKcal ?? item.fuente_kcal ?? item.fuente ?? null,
    margen: 0,
  }
}

// Adapta la comida completa a las propiedades que espera el frontend.
function normalizeMeal(meal) {
  const kcal = meal.kcal || {}

  return {
    ...meal,
    id: meal.id,
    consumida_at: meal.consumidaAt ?? meal.consumida_at,
    foto: meal.fotoUrl ?? meal.foto_url
      ? apiUrl(meal.fotoUrl ?? meal.foto_url)
      : null,
    // Las comidas con recomendación traen kcal anidado; las de texto lo traen plano.
    kcal_total: Number(kcal.total ?? meal.kcalTotal ?? meal.kcal_total ?? 0),
    kcal_min: Number(kcal.min ?? meal.kcalMin ?? meal.kcal_min ?? 0),
    kcal_max: Number(kcal.max ?? meal.kcalMax ?? meal.kcal_max ?? 0),
    items: (meal.items || []).map(normalizeItem),
  }
}

function normalizeSummary(meal) {
  const alimentos = meal.resumenAlimentos ?? meal.resumen_alimentos ?? []
  const fecha = meal.consumidaAt ?? meal.consumida_at
  const kcal = meal.kcal || {}

  return {
    id: meal.id,
    consumida_at: fecha,
    hora: fecha
      ? new Date(fecha).toLocaleTimeString('es-MX', {
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
      })
      : '',
    nombre: alimentos.join(', '),
    alimentos,
    kcal: Number(kcal.total ?? 0),
    kcal_min: Number(kcal.min ?? kcal.total ?? 0),
    kcal_max: Number(kcal.max ?? kcal.total ?? 0),
    foto: null, // la URL real se pide con mealsApi.getFotoUrl (requiere el token)
    tiene_foto: meal.tieneFoto ?? meal.tiene_foto ?? false,
    estado: meal.estado,
    origen: meal.origen,
    actividad_principal: (() => {
      const a = meal.actividadPrincipal ?? meal.actividad_principal
      return a ? { nombre: a.nombre, duracion_min: Number(a.duracionMin ?? a.duracion_min ?? 0) } : null
    })(),
  }
}

export function normalizeRecommendation(recomendacion) {
  if (!recomendacion) return null

  return {
    kcal_objetivo: Number(recomendacion.kcalObjetivo ?? 0),
    peso_kg_usado: Number(recomendacion.pesoKgUsado ?? 0),
    formula_version: recomendacion.formulaVersion,
    mensaje: recomendacion.mensaje ?? '',
    items: (recomendacion.actividades || []).map((actividad) => ({
      actividad: {
        id: actividad.actividadId,
        nombre: actividad.nombre,
        intensidad: actividad.intensidad,
        met: actividad.met,
      },
      duracion_min: actividad.duracionMin,
      sesiones: actividad.sesiones,
      kcal_estimadas: actividad.kcalEstimadas,
      es_preferida: actividad.esPreferida,
    })),
  }
}

// Convierte un alimento del borrador al formato que acepta Django.
function itemPayload(item) {
  const porcionG = Number(item.porcion_g)

  if (item.alimento_id) {
    return {
      alimentoId: item.alimento_id,
      porcionG,
    }
  }

  return {
    nombre: item.nombre.trim(),
    kcal100g: Number(item.kcal_100g),
    porcionG,
  }
}

function itemEditPayload(item) {
  const original = item.original

  if (!original) {
    return { porcionG: Number(item.porcion_g) }
  }

  const cambioPorcion =
    Number(item.porcion_g) !== Number(original.porcion_g)

  const cambioNombre =
    item.nombre !== original.nombre

  const cambioKcal =
    Number(item.kcal_100g) !== Number(original.kcal_100g)

  if (cambioNombre || cambioKcal) {
    return {
      nombre: item.nombre.trim(),
      kcal100g: Number(item.kcal_100g),
      porcionG: Number(item.porcion_g),
    }
  }

  if (cambioPorcion) {
    return { porcionG: Number(item.porcion_g) }
  }

  return null
}

export const mealsApi = {
  // Consulta las comidas registradas para el día actual.
  async getHoy() {
    const ahora = new Date()
    const fecha = [
      ahora.getFullYear(),
      String(ahora.getMonth() + 1).padStart(2, '0'),
      String(ahora.getDate()).padStart(2, '0'),
    ].join('-')

    const query = new URLSearchParams({
      desde: fecha,
      hasta: fecha,
      limit: '50',
    })

    const response = await send('GET', `/comidas?${query}`)
    const comidas = (response.data || []).map(normalizeSummary)

    return {
      comidas,
      // Estos datos todavía no los proporciona el endpoint de historial.
      meta_kcal: null,
      macros: null,
      objetivo: null,
      peso_semana: [],
    }
  },

  // Envía una fotografía. Django crea la comida y devuelve sus elementos.
  async analyze(file) {
    const form = new FormData()
    form.append('foto', file)

    const response = await send(
      'POST',
      '/estimaciones',
      form,
      true,
      { 'Idempotency-Key': generarIdempotencyKey() },
    )

    const meal = normalizeMeal(response)

    return {
      ...meal,
      comida_id: meal.id,
    }
  },

  // Pide al agente de IA que interprete una descripción en texto.
  // Devuelve la comida en borrador que creó el backend y el desglose que entendió la IA.
  async estimarTexto(texto) {
    const response = await send('POST', '/comidas/texto', { texto })

    const meal = normalizeMeal(response.comida || {})

    return {
      ...meal,
      comida_id: meal.id,
      alimentos: (response.alimentos || []).map((a) => ({
        platillo: a.platillo,
        ingrediente: a.ingrediente,
        gramos: Number(a.gramos ?? 0),
        porcion: a.porcion,
        coincidencia: a.coincidencia,
        fuente: a.fuente,
        kcal: Number(a.kcal ?? 0),
        proteina: Number(a.proteina ?? 0),
        grasa: Number(a.grasa ?? 0),
        carbohidrato: Number(a.carbohidrato ?? 0),
      })),
      totales: response.totales
        ? {
          calorias: Number(response.totales.calorias ?? 0),
          masa: Number(response.totales.masa ?? 0),
          grasa: Number(response.totales.grasa ?? 0),
          carbohidrato: Number(response.totales.carbohidrato ?? 0),
          proteina: Number(response.totales.proteina ?? 0),
        }
        : null,
      no_encontrados: response.noEncontrados ?? response.no_encontrados ?? [],
      avisos: response.avisos || [],
      fuentes: response.fuentes || [],
    }
  },

  // Confirma una comida analizada o crea una comida manual.
  async save({ comidaId, consumidaAt, items, deletedItemIds = [] }) {
    if (!items?.length) {
      throw new Error('La comida debe tener al menos un alimento.')
    }

    // Comida manual: Django crea la comida junto con todos sus elementos.
    if (!comidaId) {
      const response = await send('POST', '/comidas', {
        consumidaAt,
        items: items.map(itemPayload),
      })

      return normalizeMeal(response)
    }

    const base = `/comidas/${comidaId}`

    // 1. Actualizar los alimentos existentes que cambiaron.
    for (const item of items) {
      if (!item.itemId || !item.modificado) continue

      const payload = itemEditPayload(item)

      if (payload) {
        await send(
          'PATCH',
          `${base}/items/${item.itemId}`,
          payload,
        )
      }
    }

    // 2. Agregar los alimentos nuevos.
    for (const item of items) {
      if (item.itemId) continue

      await send(
        'POST',
        `${base}/items`,
        itemPayload(item),
      )
    }

    // 3. Eliminar los alimentos que el usuario quitó.
    for (const itemId of deletedItemIds) {
      await send(
        'DELETE',
        `${base}/items/${itemId}`,
      )
    }

    // 4. Confirmar la comida después de sincronizar sus elementos.
    const response = await send('PATCH', base, {
      estado: 'confirmada',
      consumidaAt,
    })

    return normalizeMeal(response)
  },

  // Busca alimentos en el catálogo.
  async searchAlimentos(q) {
    const query = new URLSearchParams({
      q: q.trim(),
      limit: '8',
    })

    const response = await send('GET', `/alimentos?${query}`)

    return (response.data || []).map((item) => ({
      ...item,
      kcal_100g: Number(item.kcal100g ?? 0),
      porcion_tipica_g: Number(item.porcionTipicaG ?? 0),
    }))
  },

  // Consulta el detalle de una comida.
  async getComida(id) {
    const response = await send('GET', `/comidas/${id}`)
    return normalizeMeal(response)
  },

  // `<img src="/api/v1/comidas/{id}/foto">` no envía el token Bearer y da 401. Se pide la URL
  // firmada con autenticación (redirect=false) y esa es la que se usa en la imagen.
  async getFotoUrl(id) {
    const response = await send('GET', `/comidas/${id}/foto?redirect=false`)
    const url = response?.url
    if (!url) return null
    const base = import.meta.env.VITE_API_URL
    // Almacenamiento local: la URL es relativa (/media/...) y la sirve el mismo host que la API.
    return esAbsoluta(url) || !base || !esAbsoluta(base) ? url : new URL(url, base).href
  },

  // La recomendación viene incluida en el detalle de la comida.
  // Devuelve también un resumen de la comida para dar contexto en la pantalla.
  async getRecomendacion(id) {
    const comida = await this.getComida(id)
    return {
      comida: {
        id: comida.id,
        estado: comida.estado,
        kcal_total: comida.kcal_total,
        consumida_at: comida.consumida_at,
        nombres: comida.items.map((i) => i.nombre).filter(Boolean),
      },
      recomendacion: normalizeRecommendation(comida.recomendacion),
    }
  },

  // Elimina una comida completa.
  async deleteComida(id) {
    return send('DELETE', `/comidas/${id}`)
  },

  // Consulta una página del historial.
  async getHistorial(cursor) {
    const query = new URLSearchParams()

    if (cursor) query.set('cursor', cursor)

    const suffix = query.toString()
    const response = await send(
      'GET',
      `/comidas${suffix ? `?${suffix}` : ''}`,
    )

    return {
      results: (response.data || []).map(normalizeSummary),
      next: response.meta?.nextCursor ?? null,
    }
  },

  // Envía una pregunta al asistente.
  async askHelp(mensaje) {
    const response = await send('POST', '/asistente', {
      mensaje,
      historial: [],
    })

    return response.respuesta
  },
}
