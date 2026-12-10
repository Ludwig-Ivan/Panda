
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMealDraft, calc, totals } from '../../context/MealDraft.jsx'
import { mealsApi } from '../../lib/mealsApi.js'

export default function Confirmar() {
  const nav = useNavigate()
  const {
    origen,
    comidaId,
    items,
    deletedItemIds,
    reset,
  } = useMealDraft()

  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const t = totals(items)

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
        consumidaAt: new Date().toISOString(),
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
    <main className="page narrow">
      <header>
        <h1>Confirma tu comida</h1>
        <p className="hint">Revisa el resumen antes de guardarla en tu historial.</p>
      </header>

      <section className="card form-card">
        <ul className="recap">
          {items.map((x) => (
            <li key={x.id}>
              <span>{x.nombre}<small> · {x.porcion_g} g</small></span>
              <b>{calc(x).kcal} kcal</b>
            </li>
          ))}
        </ul>

        <div className="preview">
          <span>Total aproximado</span>
          <b>{t.total} kcal</b>
        </div>

        {t.min !== t.max && (
          <small className="hint">Rango estimado: {t.min} a {t.max} kcal</small>
        )}

        {err && <p className="err box" role="alert">{err}</p>}

        <button
          type="button"
          className="btn p full"
          onClick={confirm}
          disabled={busy}
        >
          {busy ? 'Guardando…' : 'Confirmar comida'}
        </button>
      </section>

      <Link className="hint center" to="/comidas/nueva/revision">
        Volver a la revisión
      </Link>
    </main>
  )
}