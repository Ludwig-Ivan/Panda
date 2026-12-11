import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMealDraft, newItem, calc, totals } from '../../context/MealDraft.jsx'
import './meal.css'
const inRange = (v, a, b) => Number(v) >= a && Number(v) <= b
const FUENTES = { estimado_ia: 'Estimado por IA', catalogo: 'Catálogo', usuario: 'Tus datos' }

export default function Revision() {
  const nav = useNavigate()
  const { origen, fotoUrl, items, setItems, avisos = [], reset } = useMealDraft()
  const [add, setAdd] = useState({ nombre: '', porcion_g: '', kcal_100g: '' })
  const [addErr, setAddErr] = useState('')
  const [err, setErr] = useState('')
  const t = totals(items)
  const gramos = Math.round(items.reduce((s, x) => s + (Number(x.porcion_g) || 0), 0))

  useEffect(() => { if (origen === 'foto' && !fotoUrl) nav('/comidas/nueva', { replace: true }) }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const setPorcion = (id, v) => setItems(items.map((x) => (x.id === id ? { ...x, porcion_g: v === '' ? '' : Number(v) } : x)))
  const remove = (id) => setItems(items.filter((x) => x.id !== id))

  function addItem(e) {
    e.preventDefault()
    if (add.nombre.trim().length < 2) return setAddErr('Escribe el nombre del alimento.')
    if (!inRange(add.porcion_g, 1, 2000)) return setAddErr('La porción debe estar entre 1 y 2000 g.')
    if (add.kcal_100g === '' || !inRange(add.kcal_100g, 0, 900)) return setAddErr('Las kcal por 100 g deben estar entre 0 y 900.')
    setAddErr('')
    setItems([...items, newItem({ nombre: add.nombre.trim(), porcion_g: Number(add.porcion_g), kcal_100g: Number(add.kcal_100g) }, 'usuario')])
    setAdd({ nombre: '', porcion_g: '', kcal_100g: '' })
  }

  function next() {
    if (!items.length) return setErr('Agrega al menos un alimento.')
    if (items.some((x) => !inRange(x.porcion_g, 1, 2000))) return setErr('Cada porción debe estar entre 1 y 2000 g.')
    if (t.total > 5000) return setErr('El total supera el máximo permitido de 5000 kcal. Revisa las porciones.')
    setErr(''); nav('/comidas/nueva/confirmar')
  }

  return (
    <main className="page">
      <header>
        <h1>{origen === 'foto' ? 'Revisa lo que detectamos' : origen === 'texto' ? 'Revisa tu estimación' : 'Tu comida'}</h1>
        <p className="hint">Son estimaciones. Ajusta las porciones, agrega lo que falte o quita lo que sobre.</p>
      </header>

      <div className="rev">
        <div className="rev-main">
          {fotoUrl && (
            <figure className="rev-foto">
              <img src={fotoUrl} alt="Foto de tu comida" />
            </figure>
          )}

        <section className="card rev-lista">
          <div className="rev-lista-head">
            <h2>{origen === 'foto' ? 'Lo que estimamos' : 'Alimentos'}</h2>
            <small>{items.length} {items.length === 1 ? 'alimento' : 'alimentos'}</small>
          </div>

          {!items.length && <p className="hint">Aún no hay alimentos. Agrega al menos uno para continuar.</p>}

          <ul className="rev-items">
            {items.map((x) => {
              const c = calc(x)
              const conf = x.confianza == null ? null : Math.round(Number(x.confianza) * 100)
              return (
                <li key={x.id} className="rev-item">
                  <div className="rev-item-head">
                    <b className="rev-nombre">{x.nombre}</b>
                    <span className="rev-badge">{FUENTES[x.fuente] ?? 'Estimado'}</span>
                  </div>

                  <div className="rev-item-body">
                    <label className="rev-porcion">Porción
                      <span className="rev-input">
                        <input type="number" inputMode="numeric" min="1" max="2000" value={x.porcion_g} onChange={(e) => setPorcion(x.id, e.target.value)} aria-label={`Porción de ${x.nombre} en gramos`} />
                        <span aria-hidden="true">g</span>
                      </span>
                    </label>
                    <div className="rev-kcal">
                      <strong>{c.kcal}<span> kcal</span></strong>
                      {c.min !== c.max && <small>entre {c.min} y {c.max} kcal</small>}
                    </div>
                  </div>

                  {conf != null && (
                    <div className="rev-conf">
                      <span>Confianza de la IA</span>
                      <span className="rev-meter" aria-hidden="true"><i style={{ width: `${conf}%` }} /></span>
                      <b>{conf} %</b>
                    </div>
                  )}

                  {x.requiere_revision && (
                    <p className="rev-flag">Revisa la porción: es una estimación aproximada a partir de la foto.</p>
                  )}

                  <div className="rev-actions">
                    <Link className="btn sm" to={`/comidas/nueva/item/${x.id}`} aria-label={`Editar ${x.nombre}`}>Editar</Link>
                    <button type="button" className="btn sm ghost" onClick={() => remove(x.id)} aria-label={`Quitar ${x.nombre}`}>Quitar</button>
                  </div>
                </li>
              )
            })}
          </ul>

          <details className="manual-add" open={items.length === 0 || undefined}>
            <summary>Agregar un alimento manualmente</summary>
            <form className="manual-form" onSubmit={addItem} noValidate>
              <label>Nombre
                <input value={add.nombre} onChange={(e) => setAdd((p) => ({ ...p, nombre: e.target.value }))} placeholder="Ej. Yogur natural" />
              </label>
              <div className="manual-row">
                <label>Porción (g)
                  <input type="number" inputMode="numeric" min="1" max="2000" value={add.porcion_g} onChange={(e) => setAdd((p) => ({ ...p, porcion_g: e.target.value }))} />
                </label>
                <label>kcal por 100 g
                  <input type="number" inputMode="numeric" min="0" max="900" value={add.kcal_100g} onChange={(e) => setAdd((p) => ({ ...p, kcal_100g: e.target.value }))} />
                </label>
              </div>
              {addErr && <p className="err box" role="alert">{addErr}</p>}
              <button type="submit" className="btn">Agregar</button>
            </form>
          </details>
        </section>
        </div>

        <aside className="card rev-resumen">
          <small className="rev-label">Total aproximado</small>
          <div className="rev-total">{t.total}<span> kcal</span></div>
          {t.min !== t.max && (
            <div className="rev-rango">
              <span className="rev-rango-bar" aria-hidden="true">
                <i style={{ left: `${t.max > t.min ? ((t.total - t.min) / (t.max - t.min)) * 100 : 50}%` }} />
              </span>
              <span className="rev-rango-lim"><span>{t.min}</span><span>{t.max} kcal</span></span>
              <small>Rango estimado de la comida</small>
            </div>
          )}

          <dl className="rev-datos">
            <div><dt>Alimentos</dt><dd>{items.length}</dd></div>
            <div><dt>Peso total</dt><dd>{gramos} g</dd></div>
          </dl>

          {avisos.length > 0 && (
            <ul className="rev-avisos">
              {avisos.map((a) => <li key={a}>{a}</li>)}
            </ul>
          )}

          {err && <p className="err box" role="alert">{err}</p>}
          <button type="button" className="btn p full" onClick={next}>Continuar</button>
          <Link className="rev-descartar" to="/comidas/nueva" onClick={() => reset()}>Descartar</Link>
        </aside>
      </div>
    </main>
  )
}
