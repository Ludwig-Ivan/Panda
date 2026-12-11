import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronRight, Footprints, Utensils } from 'lucide-react'
import { mealsApi } from '../lib/mealsApi.js'
import s from './ComidaCard.module.css'

const fechaCorta = (iso) => new Date(iso).toLocaleString('es-MX', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false })

const ORIGEN_COMIDA = { foto: 'Foto', texto: 'Descrita con IA', manual: 'Manual' }

// Miniatura de la comida. La URL se pide con el token (un <img> directo a la API daría 401).
function FotoComida({ comida }) {
  const [url, setUrl] = useState(null)
  const [fallo, setFallo] = useState(false)

  useEffect(() => {
    if (!comida.tiene_foto) return undefined
    let alive = true
    mealsApi.getFotoUrl(comida.id).then((u) => alive && setUrl(u)).catch(() => alive && setFallo(true))
    return () => { alive = false }
  }, [comida.id, comida.tiene_foto])

  if (!comida.tiene_foto || fallo) {
    return <span className={`${s.mealFoto} ${s.mealFotoVacia}`} aria-hidden="true"><Utensils size={22} /></span>
  }
  return (
    <span className={`${s.mealFoto}${url ? '' : ` ${s.mealFotoCargando}`}`}>
      {url && <img src={url} alt="" onError={() => setFallo(true)} />}
    </span>
  )
}

// Tarjeta de una comida (inicio e historial): foto, qué se comió, hora, calorías y la actividad principal sugerida.
export default function ComidaCard({ comida: c, mostrarFecha = false }) {
  const nombre = c.alimentos?.length ? c.alimentos.join(', ') : 'Comida sin alimentos'
  return (
    <li>
      <Link className={s.meal} to={`/comidas/${c.id}`} aria-label={`${nombre}, ${c.kcal} kcal, ${c.hora}`}>
        <FotoComida comida={c} />
        <span className={s.mealTxt}>
          <b title={nombre}>{nombre}</b>
          <span className={s.mealMeta}>
            <time dateTime={c.consumida_at}>{mostrarFecha ? fechaCorta(c.consumida_at) : c.hora}</time>
            {ORIGEN_COMIDA[c.origen] && <span>· {ORIGEN_COMIDA[c.origen]}</span>}
            {c.estado === 'borrador' && <span className={s.mealDraft}>Borrador</span>}
          </span>
          {c.actividad_principal && (
            <small className={s.mealAct}>
              <Footprints size={14} aria-hidden="true" />
              ≈ {c.actividad_principal.duracion_min} min de {c.actividad_principal.nombre.toLowerCase()}
            </small>
          )}
        </span>
        <span className={s.mealKcal}>
          <b>{c.kcal}</b>
          <small>kcal</small>
        </span>
        <ChevronRight className={s.mealGo} size={18} aria-hidden="true" />
      </Link>
    </li>
  )
}

export function ComidaLista({ children }) {
  return <ul className={s.meals}>{children}</ul>
}

export function ComidasCargando({ n = 2 }) {
  return (
    <ul className={s.meals} aria-hidden="true">
      {Array.from({ length: n }, (_, i) => <li key={i} className={s.mealSkeleton} />)}
    </ul>
  )
}

export function ComidasVacio({ titulo, texto, children }) {
  return (
    <div className={s.mealsEmpty}>
      <span aria-hidden="true"><Utensils size={22} /></span>
      <p>{titulo}{texto && <small>{texto}</small>}</p>
      {children}
    </div>
  )
}
