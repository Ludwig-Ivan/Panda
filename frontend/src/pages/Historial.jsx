import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus } from 'lucide-react'
import ComidaCard, { ComidaLista, ComidasCargando, ComidasVacio } from '../components/ComidaCard.jsx'
import { mealsApi } from '../lib/mealsApi.js'
import s from './Historial.module.css'

const dayLabel = (iso) => {
  const d = new Date(iso), today = new Date(), y = new Date(); y.setDate(today.getDate() - 1)
  if (d.toDateString() === today.toDateString()) return 'Hoy'
  if (d.toDateString() === y.toDateString()) return 'Ayer'
  const opts = { weekday: 'long', day: 'numeric', month: 'long' }
  if (d.getFullYear() !== today.getFullYear()) opts.year = 'numeric'
  const txt = d.toLocaleDateString('es-MX', opts)
  return txt.charAt(0).toUpperCase() + txt.slice(1)
}

export default function Historial() {
  const [list, setList] = useState([])
  const [next, setNext] = useState(null)
  const [state, setState] = useState('loading') // loading | ok | error
  const [more, setMore] = useState(false)
  const [errMore, setErrMore] = useState(false)

  async function load(cursor) {
    if (!cursor) setState('loading')
    setErrMore(false)
    try {
      const r = await mealsApi.getHistorial(cursor)
      setList((l) => (cursor ? [...l, ...r.results] : r.results)); setNext(r.next); setState('ok')
    } catch {
      if (cursor) setErrMore(true)
      else setState('error')
    } finally { setMore(false) }
  }
  useEffect(() => { load() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // Agrupa por día (la API ya entrega de la más reciente a la más antigua).
  const groups = [...list.reduce((m, c) => {
    const k = new Date(c.consumida_at).toDateString()
    if (!m.has(k)) m.set(k, { key: k, label: dayLabel(c.consumida_at), items: [] })
    m.get(k).items.push(c); return m
  }, new Map()).values()]

  return (
    <main className={s.page}>
      <header className={s.head}>
        <div>
          <h1>Historial</h1>
          <p className={s.sub}>Tus comidas, de la más reciente a la más antigua.</p>
        </div>
        <Link className={s.nueva} to="/comidas/nueva"><Plus size={18} aria-hidden="true" /> Registrar comida</Link>
      </header>

      {state === 'loading' && (
        <section className={s.day} aria-busy="true">
          <div className={`${s.dayHead} ${s.skelHead}`} aria-hidden="true"><span /><span /></div>
          <ComidasCargando n={3} />
        </section>
      )}

      {state === 'error' && (
        <div className={s.error} role="alert">
          <p>No pudimos cargar tu historial.</p>
          <button type="button" className="btn" onClick={() => load()}>Reintentar</button>
        </div>
      )}

      {state === 'ok' && list.length === 0 && (
        <ComidasVacio titulo="Aún no hay comidas guardadas." texto="Cuando registres tus comidas aparecerán aquí, agrupadas por día.">
          <Link className="btn p" to="/comidas/nueva">Registrar mi primera comida</Link>
        </ComidasVacio>
      )}

      {state === 'ok' && groups.map((g) => {
        const confirmadas = g.items.filter((c) => c.estado === 'confirmada')
        const total = confirmadas.reduce((a, c) => a + c.kcal, 0)
        const borradores = g.items.length - confirmadas.length
        return (
          <section className={s.day} key={g.key} aria-label={g.label}>
            <div className={s.dayHead}>
              <div>
                <h2>{g.label}</h2>
                <small>
                  {g.items.length} {g.items.length === 1 ? 'comida' : 'comidas'}
                  {borradores > 0 && ` · ${borradores} en borrador`}
                </small>
              </div>
              <span className={s.dayTotal} title="Solo cuenta las comidas confirmadas">
                <b>{total.toLocaleString('es-MX')}</b> kcal
              </span>
            </div>
            <ComidaLista>
              {g.items.map((c) => <ComidaCard key={c.id} comida={c} />)}
            </ComidaLista>
          </section>
        )
      })}

      {errMore && <p className="err box" role="alert">No pudimos cargar más comidas. Inténtalo de nuevo.</p>}
      {state === 'ok' && next && (
        <button type="button" className={`btn ${s.more}`} disabled={more} onClick={() => { setMore(true); load(next) }}>
          {more ? 'Cargando…' : 'Cargar comidas anteriores'}
        </button>
      )}
      {state === 'ok' && !next && list.length > 0 && <p className={s.fin}>No hay más comidas registradas.</p>}
    </main>
  )
}
