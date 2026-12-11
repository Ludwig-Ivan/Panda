import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMealDraft, newItem } from '../../context/MealDraft.jsx'
import { mealsApi } from '../../lib/mealsApi.js'
import { Sparkles } from 'lucide-react'
import './meal.css'

const EJEMPLOS = [
  '2 tacos de pollo y un agua de jamaica',
  '150 g de arroz blanco y 100 g de frijol negro cocido',
  'Un plato de pozole y una manzana',
]

function mensajeError(e) {
  if (e?.code === 'TEXT_NOT_UNDERSTOOD') {
    return 'No entendí bien la descripción. Nombra los alimentos y, si puedes, la cantidad (ej. «2 tacos de pollo»).'
  }
  if (e?.code === 'FOOD_NOT_FOUND') {
    return 'No encontramos esos alimentos en la base de composición. Prueba con nombres más comunes o escribe los gramos.'
  }
  if (e?.status === 429) {
    return 'Hiciste varios intentos seguidos. Espera un momento y vuelve a intentarlo.'
  }
  if (e?.status === 503) {
    return 'El agente de IA no está disponible en este momento. Inténtalo de nuevo en unos minutos.'
  }
  return e?.message || 'No pudimos analizar tu descripción. Inténtalo de nuevo.'
}

function Macros({ dato }) {
  const macros = [
    ['Proteína', dato.proteina],
    ['Grasa', dato.grasa],
    ['Carbohidratos', dato.carbohidrato],
  ]
  if (!macros.some(([, v]) => v > 0)) return null

  return (
    <ul className="ai-macros" aria-label="Macronutrientes estimados">
      {macros.map(([nombre, valor]) => (
        <li key={nombre}>
          <small>{nombre}</small>
          <b>{Math.round(valor)} g</b>
        </li>
      ))}
    </ul>
  )
}

export default function Describir() {
  const nav = useNavigate()
  const { setComidaId, setItems, setOrigen } = useMealDraft()
  const [texto, setTexto] = useState('')
  const [estado, setEstado] = useState('idle') // idle | loading | done
  const [err, setErr] = useState('')
  const [res, setRes] = useState(null)

  async function analizar(e) {
    e?.preventDefault()
    const limpio = texto.trim()
    if (limpio.length < 3) {
      setErr('Escribe lo que comiste (al menos 3 caracteres).')
      return
    }

    setErr('')
    setRes(null)
    setEstado('loading')

    try {
      const r = await mealsApi.estimarTexto(limpio)
      setRes(r)
      setEstado('done')
    } catch (e) {
      setErr(mensajeError(e))
      setEstado('idle')
    }
  }

  function usarEstimacion() {
    if (!res) return
    setOrigen('texto')
    setComidaId(res.comida_id)
    setItems(res.items.map((x) => newItem(x, 'ia')))
    nav('/comidas/nueva/revision')
  }

  const totales = res?.totales

  return (
    <main className="page narrow desc">
      <Link className="det-volver" to="/comidas/nueva">← Cambiar forma de registro</Link>
      <header>
        <h1>Describe tu comida</h1>
        <p className="hint">
          Escribe lo que comiste con tus palabras. El agente de IA identifica los alimentos y estima las
          calorías; tú lo revisas antes de guardarlo.
        </p>
      </header>

      <form className="card ai-form" onSubmit={analizar} noValidate>
        <div className="desc-label">
          <label htmlFor="descripcion">¿Qué comiste?</label>
          <small className={texto.length > 450 ? 'casi' : ''}>{texto.length}/500</small>
        </div>
        <textarea
          id="descripcion"
          rows={4}
          maxLength={500}
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          placeholder="Ej. 2 tacos de res, 4 burritos de adobada y una cocacola"
          disabled={estado === 'loading'}
        />
        <small className="desc-ej">Prueba con un ejemplo:</small>
        <div className="examples" aria-label="Ejemplos">
          {EJEMPLOS.map((ej) => (
            <button
              type="button"
              key={ej}
              className="chip"
              onClick={() => setTexto(ej)}
              disabled={estado === 'loading'}
            >
              {ej}
            </button>
          ))}
        </div>
        {err && <p className="err box" role="alert">{err}</p>}
        <button className="btn p full desc-btn" disabled={estado === 'loading' || texto.trim().length < 3}>
          <Sparkles size={18} aria-hidden="true" />
          {estado === 'loading' ? 'Analizando…' : 'Analizar con IA'}
        </button>
        <p className="desc-nota">
          La IA interpreta la descripción; las calorías salen de una base de composición de alimentos.
        </p>
      </form>

      {estado === 'loading' && (
        <section className="card ai-wait" role="status" aria-live="polite">
          <span className="dot" /> <span className="dot" /> <span className="dot" />
          <p className="hint">El agente está leyendo tu descripción y buscando los alimentos…</p>
        </section>
      )}

      {estado === 'done' && res && (
        <section className="card ai-result" aria-live="polite">
          <div className="ai-head">
            <div>
              <small>El agente entendió</small>
              <h2>{res.alimentos.length} alimento{res.alimentos.length === 1 ? '' : 's'}</h2>
            </div>
            <div className="ai-total">
              <b>{Math.round(totales?.calorias ?? res.kcal_total)}</b>
              <span>kcal en total</span>
            </div>
          </div>

          {totales && <Macros dato={totales} />}

          <ul className="ai-list">
            {res.alimentos.map((a, i) => (
              <li key={`${a.ingrediente}-${i}`}>
                <div className="ai-food">
                  <b>{a.platillo || a.ingrediente}</b>
                  <small>
                    {a.gramos} g · {a.porcion === 'estimada' ? 'porción estimada' : 'porción indicada'}
                  </small>
                </div>
                <div className="ai-kcal">
                  <b>{Math.round(a.kcal)} kcal</b>
                  <span className="badge" title={a.coincidencia}>
                    {a.fuente?.startsWith('USDA') ? 'USDA' : a.fuente || 'base'}
                  </span>
                </div>
                <p className="ai-match">
                  Coincide con <em>{a.coincidencia}</em>
                </p>
              </li>
            ))}
          </ul>

          {res.no_encontrados.length > 0 && (
            <div className="warn box" role="alert">
              <b>No se pudieron estimar:</b>
              <ul>
                {res.no_encontrados.map((n, i) => (
                  <li key={`${n.ingrediente}-${i}`}>
                    {n.ingrediente} ({Math.round(n.gramos)} g)
                    {n.motivo === 'fuente_no_disponible' ? ' — fuente no disponible' : ''}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {res.avisos.length > 0 && (
            <ul className="ai-avisos">
              {res.avisos.map((aviso) => (
                <li key={aviso}>{aviso}</li>
              ))}
            </ul>
          )}

          <div className="row-btns">
            <button type="button" className="btn p" onClick={usarEstimacion}>
              Revisar y continuar
            </button>
            <button type="button" className="btn" onClick={analizar} disabled={estado === 'loading'}>
              Analizar de nuevo
            </button>
          </div>
        </section>
      )}

    </main>
  )
}
