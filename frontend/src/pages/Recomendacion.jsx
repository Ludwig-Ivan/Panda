import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import SelectorActividad from '../components/SelectorActividad.jsx'
import { mealsApi } from '../lib/mealsApi.js'

export default function Recomendacion() {
  const { id } = useParams()
  const [r, setR] = useState(null)
  const [state, setState] = useState('loading')

  useEffect(() => {
    let alive = true
    mealsApi.getRecomendacion(id).then((x) => { if (alive) { setR(x); setState('ok') } }).catch(() => alive && setState('error'))
    return () => { alive = false }
  }, [id])

  return (
    <main className="page narrow">
      <header>
        <h1>Actividad recomendada</h1>
        {r && <p className="hint">Para gastar una energía similar a la de esta comida ({r.kcal_objetivo} kcal), elige la opción que mejor se acomode a tu día. Cada tarjeta indica el tiempo por sesión y el total. No es obligatorio compensar lo que comes con ejercicio.</p>}
      </header>
      {state === 'loading' && <p className="hint" role="status">Calculando opciones…</p>}
      {state === 'error' && <p className="err box" role="alert">No pudimos cargar las recomendaciones.</p>}
      {r && (
        <>
          <section className="card">
            <SelectorActividad items={r.items} id="actividad-recomendada" etiqueta="Actividades disponibles" />
          </section>
          <small className="hint">Calculado con un peso de {r.peso_kg_usado} kg (fórmula {r.formula_version}). Son estimaciones orientativas y no sustituyen la guía de un profesional del deporte o de la salud.</small>
        </>
      )}
      <Link className="btn" to={`/comidas/${id}`}>Volver a la comida</Link>
    </main>
  )
}
