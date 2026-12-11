import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import SelectorActividad from '../components/SelectorActividad.jsx'
import { mealsApi, normalizeRecommendation } from '../lib/mealsApi.js'
import './meal/meal.css'

const ORIGENES = { foto: 'Registrada con foto', texto: 'Descrita con IA', manual: 'Registro manual' }
const FUENTES = { estimado_ia: 'Estimado por IA', catalogo: 'Catálogo', usuario: 'Tus datos' }

function fechaLarga(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  const hoy = new Date()
  const ayer = new Date(hoy); ayer.setDate(hoy.getDate() - 1)
  const mismoDia = (a, b) => a.toDateString() === b.toDateString()
  const hora = d.toLocaleTimeString('es-MX', { hour: '2-digit', minute: '2-digit', hour12: false })
  if (mismoDia(d, hoy)) return `Hoy, ${hora}`
  if (mismoDia(d, ayer)) return `Ayer, ${hora}`
  const dia = d.toLocaleDateString('es-MX', { weekday: 'long', day: 'numeric', month: 'long' })
  return `${dia.charAt(0).toUpperCase()}${dia.slice(1)}, ${hora}`
}

// La foto se pide con autenticación; mientras tanto se muestra un marcador y, si falla, un ícono.
function FotoComida({ id, tieneFoto }) {
  const [url, setUrl] = useState(null)
  const [estado, setEstado] = useState(tieneFoto ? 'cargando' : 'sin-foto') // cargando | ok | error | sin-foto

  useEffect(() => {
    if (!tieneFoto) return undefined
    let alive = true
    mealsApi.getFotoUrl(id)
      .then((u) => { if (alive) { setUrl(u); if (!u) setEstado('error') } })
      .catch(() => alive && setEstado('error'))
    return () => { alive = false }
  }, [id, tieneFoto])

  if (estado === 'sin-foto' || estado === 'error') {
    return (
      <div className="det-foto det-foto-vacia">
        <span aria-hidden="true">🍽️</span>
        <small>{estado === 'error' ? 'No pudimos cargar la foto' : 'Sin foto'}</small>
      </div>
    )
  }
  return (
    <div className={`det-foto${estado === 'cargando' ? ' cargando' : ''}`}>
      {url && (
        <img
          src={url}
          alt="Foto de la comida"
          onLoad={() => setEstado('ok')}
          onError={() => setEstado('error')}
        />
      )}
    </div>
  )
}

export default function ComidaDetalle() {
  const { id } = useParams()
  const nav = useNavigate()
  const [m, setM] = useState(null)
  const [state, setState] = useState('loading') // loading | ok | notfound | error
  const [ask, setAsk] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')

  useEffect(() => {
    let alive = true
    setState('loading')
    mealsApi.getComida(id)
      .then((r) => { if (alive) { setM(r); setState('ok') } })
      .catch((e) => alive && setState(e.status === 404 ? 'notfound' : 'error'))
    return () => { alive = false }
  }, [id])

  async function del() {
    setBusy(true); setErr('')
    try { await mealsApi.deleteComida(id); nav('/inicio', { replace: true }) }
    catch { setErr('No pudimos eliminar la comida. Inténtalo de nuevo.'); setBusy(false) }
  }

  if (state === 'loading') {
    return (
      <main className="page det">
        <div className="det-skeleton" role="status" aria-label="Cargando la comida">
          <span /><span /><span />
        </div>
      </main>
    )
  }
  if (state !== 'ok') {
    return (
      <main className="page narrow">
        <p className={state === 'error' ? 'err box' : 'ok box'} role="alert">
          {state === 'notfound' ? 'No encontramos esta comida.' : 'No pudimos cargar la comida. Inténtalo de nuevo.'}
        </p>
        <Link className="btn" to="/inicio">Volver al inicio</Link>
      </main>
    )
  }

  const rec = normalizeRecommendation(m.recomendacion)
  const gramos = Math.round(m.items.reduce((s, x) => s + (Number(x.porcion_g) || 0), 0))
  const hayRango = m.kcal_min !== m.kcal_max
  const posicion = m.kcal_max > m.kcal_min ? ((m.kcal_total - m.kcal_min) / (m.kcal_max - m.kcal_min)) * 100 : 50
  const tieneFoto = Boolean(m.fotoGuardada ?? m.foto_guardada ?? m.foto)

  return (
    <main className="page det">
      <Link className="det-volver" to="/inicio">← Volver al inicio</Link>

      <header className="det-head">
        <div>
          <h1>{fechaLarga(m.consumida_at)}</h1>
          <p className="hint">{ORIGENES[m.origen] ?? 'Comida'} · {m.items.length} {m.items.length === 1 ? 'alimento' : 'alimentos'} · {gramos} g</p>
        </div>
        <span className={`det-estado ${m.estado}`}>{m.estado === 'confirmada' ? 'Confirmada' : 'Borrador'}</span>
      </header>

      <section className="det-hero">
        <FotoComida id={m.id} tieneFoto={tieneFoto} />

        <div className="card det-resumen">
          <small className="rev-label">Total aproximado</small>
          <div className="rev-total">{m.kcal_total}<span> kcal</span></div>
          {hayRango && (
            <div className="rev-rango">
              <span className="rev-rango-bar" aria-hidden="true"><i style={{ left: `${posicion}%` }} /></span>
              <span className="rev-rango-lim"><span>{m.kcal_min}</span><span>{m.kcal_max} kcal</span></span>
              <small>Rango estimado de la comida</small>
            </div>
          )}
          <dl className="rev-datos">
            <div><dt>Alimentos</dt><dd>{m.items.length}</dd></div>
            <div><dt>Peso total</dt><dd>{gramos} g</dd></div>
          </dl>
        </div>
      </section>

      <div className="det-grid">
        <section className="card det-card">
          <h2>Alimentos</h2>
          <ul className="det-items">
            {m.items.map((x) => (
              <li key={x.id}>
                <div className="det-food">
                  <b>{x.nombre}</b>
                  <div className="det-tags">
                    <small>{x.porcion_g} g</small>
                    {x.origen === 'usuario'
                      ? <span className="rev-badge">Agregado por ti</span>
                      : x.fuente && <span className="rev-badge">{FUENTES[x.fuente] ?? x.fuente}</span>}
                  </div>
                </div>
                <div className="conf-kcal">
                  <b>{x.kcal} kcal</b>
                  {x.kcal_min !== x.kcal_max && <small>{x.kcal_min}–{x.kcal_max}</small>}
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section className="card det-card">
          <h2>Movimiento equivalente</h2>
          <p className="det-sub">Tiempo estimado para gastar una energía similar a la de esta comida. Puedes repartirlo en varios momentos; no es obligatorio compensar lo que comes.</p>
          {rec?.items.length
            ? <SelectorActividad items={rec.items} id="actividad-comida" etiqueta="Elige una actividad" />
            : <p className="det-vacio">{rec?.mensaje || (m.estado === 'confirmada' ? 'Todavía no hay una recomendación para esta comida.' : 'Confirma la comida para ver actividades sugeridas.')}</p>}
        </section>
      </div>

      {m.avisos?.length > 0 && (
        <ul className="rev-avisos det-avisos">
          {m.avisos.map((a) => <li key={a}>{a}</li>)}
        </ul>
      )}

      <section className="det-peligro">
        {!ask ? (
          <button type="button" className="btn det-eliminar" onClick={() => setAsk(true)}>Eliminar comida</button>
        ) : (
          <div className="det-confirmar" role="alertdialog" aria-label="Confirmar eliminación">
            <p><b>¿Eliminar esta comida?</b> Se borrarán sus alimentos y su foto. Esta acción no se puede deshacer.</p>
            {err && <p className="err box" role="alert">{err}</p>}
            <div className="row-btns">
              <button type="button" className="btn" onClick={() => setAsk(false)} disabled={busy}>Cancelar</button>
              <button type="button" className="btn det-eliminar solido" onClick={del} disabled={busy}>{busy ? 'Eliminando…' : 'Sí, eliminar'}</button>
            </div>
          </div>
        )}
      </section>
    </main>
  )
}
