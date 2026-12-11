
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMealDraft, calc, totals } from '../../context/MealDraft.jsx'
import { mealsApi } from '../../lib/mealsApi.js'
import './meal.css'

const ORIGENES = { foto: 'Registrada con foto', texto: 'Descrita con IA', manual: 'Registro manual' }

export default function Confirmar() {
  const nav = useNavigate()
  const {
    origen,
    comidaId,
    fotoUrl,
    items,
    deletedItemIds,
    reset,
  } = useMealDraft()

  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [ahora] = useState(() => new Date())
  const t = totals(items)
  const gramos = Math.round(items.reduce((s, x) => s + (Number(x.porcion_g) || 0), 0))
  const hora = ahora.toLocaleTimeString('es-MX', { hour: '2-digit', minute: '2-digit', hour12: false })

  useEffect(() => {
    if (!items.length) nav('/comidas/nueva/revision', { replace: true })
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  async function confirm() {
    setBusy(true)
    setErr('')

    try {
      const r = await mealsApi.save({
        comidaId,
        origen,
        consumidaAt: ahora.toISOString(),
        items,
        deletedItemIds,
      })

      const id = r.id ?? comidaId
      reset()
      nav(`/comidas/${id}`, { replace: true })
    } catch {
      setErr('No pudimos guardar la comida. Inténtalo de nuevo.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="page narrow conf">
      <header>
        <h1>Confirma tu comida</h1>
        <p className="hint">Revisa el resumen antes de guardarla en tu historial.</p>
      </header>

      <section className="card conf-card">
        <div className="conf-head">
          {fotoUrl
            ? <img className="conf-thumb" src={fotoUrl} alt="Foto de tu comida" />
            : <span className="conf-thumb conf-thumb-vacia" aria-hidden="true">🍽️</span>}
          <div className="conf-meta">
            <b>Hoy, {hora}</b>
            <small>{ORIGENES[origen] ?? 'Comida'} · {items.length} {items.length === 1 ? 'alimento' : 'alimentos'} · {gramos} g</small>
          </div>
        </div>

        <ul className="conf-items">
          {items.map((x) => {
            const c = calc(x)
            return (
              <li key={x.id}>
                <div className="conf-food">
                  <span>{x.nombre}</span>
                  <small>{x.porcion_g} g</small>
                </div>
                <div className="conf-kcal">
                  <b>{c.kcal} kcal</b>
                  {c.min !== c.max && <small>{c.min}–{c.max}</small>}
                </div>
              </li>
            )
          })}
        </ul>

        <div className="conf-total">
          <div>
            <span className="rev-label">Total aproximado</span>
            {t.min !== t.max && <small>Rango estimado: {t.min} a {t.max} kcal</small>}
          </div>
          <b>{t.total}<span> kcal</span></b>
        </div>

        <p className="conf-nota">Es una estimación. Podrás consultarla o borrarla después desde tu historial.</p>

        {err && <p className="err box" role="alert">{err}</p>}

        <div className="conf-btns">
          <Link className="btn" to="/comidas/nueva/revision">Volver a la revisión</Link>
          <button type="button" className="btn p" onClick={confirm} disabled={busy}>
            {busy ? 'Guardando…' : 'Confirmar comida'}
          </button>
        </div>
      </section>
    </main>
  )
}
