import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Check, AlertTriangle, SearchX } from 'lucide-react'
import Orb from '../../components/Orb.jsx'
import { useMealDraft, newItem } from '../../context/MealDraft.jsx'
import { mealsApi } from '../../lib/mealsApi.js'
import './meal.css'

// Pasos orientativos: el backend no informa el avance, así que avanzan con el tiempo
// y el último se queda activo hasta que llega la respuesta.
const PASOS = ['Identificando alimentos', 'Estimando porciones', 'Calculando calorías']
const MS_PASO = 2200

function mensajeError(e) {
  switch (e?.code) {
    case 'NO_FOOD_DETECTED': return { vacio: true }
    case 'DAILY_LIMIT_REACHED': return { texto: 'Llegaste al límite de estimaciones de hoy. Puedes registrar tu comida manualmente.', sinReintento: true }
    case 'IMAGE_TOO_SMALL':
    case 'UNSUPPORTED_MEDIA_TYPE':
    case 'PAYLOAD_TOO_LARGE': return { texto: e.message || 'No pudimos usar esta foto. Prueba con otra.', sinReintento: true }
    case 'VISION_UNAVAILABLE': return { texto: 'El análisis de fotos no está disponible en este momento. Intenta de nuevo en unos minutos o registra los alimentos manualmente.' }
    default:
      if (e?.status === 401) return { texto: 'Tu sesión expiró. Inicia sesión de nuevo.', sinReintento: true }
      return { texto: 'No pudimos analizar la foto. Revisa tu conexión e inténtalo de nuevo.' }
  }
}

export default function Analizando() {
  const nav = useNavigate()
  const { foto, fotoUrl, setItems, setComidaId, setAvisos, reset } = useMealDraft()
  const [paso, setPaso] = useState(0)
  const [state, setState] = useState('loading') // loading | error | empty
  const [error, setError] = useState(null)
  const [tries, setTries] = useState(0)

  useEffect(() => {
    if (!foto) { nav('/comidas/nueva', { replace: true }); return }
    let alive = true
    setState('loading'); setPaso(0); setError(null)
    const t = setInterval(() => setPaso((n) => Math.min(n + 1, PASOS.length - 1)), MS_PASO)
    mealsApi.analyze(foto)
      .then((r) => {
        if (!alive) return
        if (!r.items?.length) return setState('empty')
        setComidaId(r.comida_id)
        setItems(r.items.map((x) => newItem(x, 'ia')))
        setAvisos(r.avisos)
        nav('/comidas/nueva/revision', { replace: true })
      })
      .catch((e) => {
        if (!alive) return
        const m = mensajeError(e)
        if (m.vacio) return setState('empty')
        setError(m); setState('error')
      })
      .finally(() => clearInterval(t))
    return () => { alive = false; clearInterval(t) }
  }, [tries]) // eslint-disable-line react-hooks/exhaustive-deps

  const cargando = state === 'loading'

  return (
    <main className="page narrow ana">
      <div className={`ana-foto${cargando ? ' on' : ''}${state === 'error' ? ' fallo' : ''}`}>
        {fotoUrl && <img src={fotoUrl} alt="Tu comida" />}
        {cargando && (
          <>
            <span className="ana-linea" aria-hidden="true" />
            <span className="ana-esq" aria-hidden="true"><i /><i /><i /><i /></span>
          </>
        )}
      </div>

      {cargando && (
        <section className="ana-panel" aria-live="polite">
          <div className="ana-titulo">
            <Orb size={52} thinking />
            <div>
              <h1>Analizando tu comida</h1>
              <p role="status">{PASOS[paso]}…</p>
            </div>
          </div>
          <ol className="ana-pasos">
            {PASOS.map((t, n) => (
              <li key={t} className={n < paso ? 'hecho' : n === paso ? 'activo' : ''}>
                <span className="ana-punto" aria-hidden="true">{n < paso ? <Check size={13} strokeWidth={3} /> : n + 1}</span>
                {t}
              </li>
            ))}
          </ol>
          <p className="ana-nota">Suele tardar unos segundos. Después podrás revisar y corregir todo.</p>
          <Link className="ana-cancelar" to="/comidas/nueva" onClick={() => reset()}>Cancelar</Link>
        </section>
      )}

      {state === 'error' && (
        <section className="ana-panel ana-res" role="alert">
          <span className="ana-res-ico err"><AlertTriangle size={24} aria-hidden="true" /></span>
          <h1>No se pudo analizar</h1>
          <p>{error?.texto}</p>
          <div className="ana-btns">
            {!error?.sinReintento && <button type="button" className="btn p" onClick={() => setTries((n) => n + 1)}>Reintentar</button>}
            <Link className={`btn${error?.sinReintento ? ' p' : ''}`} to="/comidas/nueva/foto">Cambiar foto</Link>
            <Link className="btn" to="/comidas/nueva/revision">Agregar manualmente</Link>
          </div>
        </section>
      )}

      {state === 'empty' && (
        <section className="ana-panel ana-res" role="status">
          <span className="ana-res-ico"><SearchX size={24} aria-hidden="true" /></span>
          <h1>No encontramos comida</h1>
          <p>No identificamos alimentos en esta foto. Prueba con una más cercana y bien iluminada, o agrégalos a mano.</p>
          <div className="ana-btns">
            <Link className="btn p" to="/comidas/nueva/foto">Probar otra foto</Link>
            <Link className="btn" to="/comidas/nueva/revision">Agregar manualmente</Link>
          </div>
        </section>
      )}
    </main>
  )
}
