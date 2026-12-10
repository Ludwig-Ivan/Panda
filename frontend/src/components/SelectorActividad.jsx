import { useState } from 'react'
import { formatoActividad } from '../lib/actividad.js'

// Desplegable de actividades recomendadas: cada opción muestra su tiempo y,
// debajo, el detalle de la actividad elegida.
// Con `compacto` solo muestra el desplegable (actividad — tiempo) y el tiempo de la elegida.
export default function SelectorActividad({ items, id = 'actividad', etiqueta = 'Elige una actividad', compacto = false }) {
  const [seleccion, setSeleccion] = useState(() => (items[0] ? String(items[0].actividad.id) : ''))

  if (!items?.length) return null

  const actual = items.find((x) => String(x.actividad.id) === seleccion) || items[0]
  const tiempo = formatoActividad(actual)

  if (compacto) {
    return (
      <div className="act-selector compacto">
        <label htmlFor={id}>{etiqueta}</label>
        <select id={id} value={String(actual.actividad.id)} onChange={(e) => setSeleccion(e.target.value)}>
          {items.map((x) => (
            <option key={x.actividad.id} value={String(x.actividad.id)}>
              {x.actividad.nombre} — {formatoActividad(x).corto}
            </option>
          ))}
        </select>
        <p className="act-tiempo" aria-live="polite">
          {tiempo.sesiones > 1
            ? `${tiempo.porSesion} min por sesión · ${tiempo.sesiones} sesiones (${tiempo.total} min en total)`
            : `Tiempo: ${tiempo.total} min`}
        </p>
      </div>
    )
  }

  return (
    <div className="act-selector">
      <label htmlFor={id}>{etiqueta}</label>
      <select id={id} value={String(actual.actividad.id)} onChange={(e) => setSeleccion(e.target.value)}>
        {items.map((x) => (
          <option key={x.actividad.id} value={String(x.actividad.id)}>
            {x.actividad.nombre} — {formatoActividad(x).corto}
          </option>
        ))}
      </select>

      <div className="act-detalle" aria-live="polite">
        <div className="act-detalle-head">
          <b>{actual.actividad.nombre}</b>
          {actual.es_preferida && <span className="pill fav">Una de tus favoritas</span>}
        </div>
        <p className="act-tiempo">
          {tiempo.sesiones > 1
            ? `${tiempo.porSesion} min por sesión · ${tiempo.sesiones} sesiones · ${tiempo.total} min en total`
            : `${tiempo.total} min en una sesión`}
        </p>
        <small>{actual.actividad.intensidad} · ≈ {actual.kcal_estimadas} kcal</small>
      </div>
    </div>
  )
}
