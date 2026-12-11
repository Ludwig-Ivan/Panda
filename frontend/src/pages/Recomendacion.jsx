import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Footprints, Bike, Flame, Heart, Info, Settings2 } from 'lucide-react'
import { mealsApi } from '../lib/mealsApi.js'
import { formatoActividad } from '../lib/actividad.js'
import './meal/meal.css'

const INTENSIDAD = {
  ligera: { texto: 'Ligera', Icono: Footprints },
  moderada: { texto: 'Moderada', Icono: Bike },
  vigorosa: { texto: 'Vigorosa', Icono: Flame },
}
const kcalTxt = (n) => Math.round(Number(n) || 0).toLocaleString('es-MX')

function Opcion({ item, sugerida }) {
  const { actividad } = item
  const t = formatoActividad(item)
  const int = INTENSIDAD[actividad.intensidad] || INTENSIDAD.ligera
  return (
    <li className={`reco-op ${actividad.intensidad}${sugerida ? ' sugerida' : ''}`}>
      <span className="reco-ico" aria-hidden="true"><int.Icono size={22} /></span>
      <div className="reco-txt">
        <div className="reco-nombre">
          <b>{actividad.nombre}</b>
          {sugerida && <span className="reco-tag">Sugerida</span>}
          {item.es_preferida && <span className="reco-tag fav"><Heart size={11} aria-hidden="true" /> Favorita</span>}
        </div>
        <small>{int.texto} · {Number(actividad.met).toLocaleString('es-MX', { maximumFractionDigits: 1 })} MET · ≈ {kcalTxt(item.kcal_estimadas)} kcal</small>
      </div>
      <div className="reco-tiempo">
        {t.sesiones > 1 ? (
          <>
            <b>{t.sesiones} × {t.porSesion} min</b>
            <small>{t.total} min en total</small>
          </>
        ) : (
          <>
            <b>{t.total} min</b>
            <small>en una sesión</small>
          </>
        )}
      </div>
    </li>
  )
}

export default function Recomendacion() {
  const { id } = useParams()
  const [data, setData] = useState(null)
  const [state, setState] = useState('loading')
  const [intento, setIntento] = useState(0)

  useEffect(() => {
    let alive = true
    setState('loading')
    mealsApi.getRecomendacion(id)
      .then((x) => { if (alive) { setData(x); setState('ok') } })
      .catch((e) => alive && setState(e?.status === 404 ? 'noexiste' : 'error'))
    return () => { alive = false }
  }, [id, intento])

  const comida = data?.comida
  const r = data?.recomendacion
  const items = r?.items || []
  const titulo = comida?.nombres.length ? comida.nombres.slice(0, 3).join(', ') : 'Tu comida'

  return (
    <main className="page narrow reco">
      <Link className="det-volver" to={`/comidas/${id}`}>← Volver a la comida</Link>
      <header>
        <h1>Actividad recomendada</h1>
        <p className="hint">Opciones para gastar una energía parecida a la de esta comida. Elige la que mejor se acomode a tu día; no es obligatorio compensar lo que comes.</p>
      </header>

      {state === 'loading' && (
        <div className="reco-skel" role="status" aria-label="Calculando opciones">
          <span /><span /><span />
        </div>
      )}

      {state === 'error' && (
        <section className="card reco-estado" role="alert">
          <p>No pudimos cargar las recomendaciones.</p>
          <button type="button" className="btn" onClick={() => setIntento((n) => n + 1)}>Reintentar</button>
        </section>
      )}

      {state === 'noexiste' && (
        <section className="card reco-estado" role="alert">
          <p>No encontramos esta comida. Puede que se haya eliminado.</p>
          <Link className="btn" to="/historial">Ir al historial</Link>
        </section>
      )}

      {state === 'ok' && (
        <>
          <section className="reco-resumen" aria-label="Comida">
            <div>
              <small>Comida</small>
              <b>{titulo}</b>
            </div>
            <div className="reco-kcal">
              <b>{kcalTxt(r?.kcal_objetivo || comida.kcal_total)}</b>
              <small>kcal a equilibrar</small>
            </div>
          </section>

          {!r && (
            <section className="card reco-estado">
              <p>
                {comida.estado === 'borrador'
                  ? 'Esta comida sigue en borrador. Confírmala para calcular las actividades que la equilibran.'
                  : 'Esta comida no tiene actividades calculadas.'}
              </p>
              <Link className="btn p" to={`/comidas/${id}`}>Ver la comida</Link>
            </section>
          )}

          {r && items.length === 0 && (
            <section className="card reco-estado">
              <p>{r.mensaje || 'Hoy no encontramos actividades que encajen con tu perfil. Cualquier movimiento ligero suma.'}</p>
              <small className="hint">Las opciones dependen de tu nivel de actividad y de un tiempo máximo razonable por día.</small>
              <div className="reco-btns">
                <Link className="btn" to="/ajustes/actividades">Elegir actividades preferidas</Link>
                <Link className="btn" to="/ajustes/perfil">Revisar mi perfil</Link>
              </div>
            </section>
          )}

          {items.length > 0 && (
            <>
              {r.mensaje && <p className="reco-mensaje"><Info size={16} aria-hidden="true" /> <span>{r.mensaje}</span></p>}
              <ul className="reco-lista" aria-label={`${items.length} opciones de actividad`}>
                {items.map((x, n) => <Opcion key={x.actividad.id} item={x} sugerida={n === 0} />)}
              </ul>
              <Link className="reco-ajustar" to="/ajustes/actividades"><Settings2 size={16} aria-hidden="true" /> Cambiar mis actividades preferidas</Link>
            </>
          )}

          {r && (
            <small className="reco-fuente">
              Cálculo con {r.peso_kg_usado.toLocaleString('es-MX', { maximumFractionDigits: 1 })} kg de peso (fórmula {r.formula_version}). Son estimaciones orientativas y no sustituyen la guía de un profesional de la salud o del deporte.
            </small>
          )}
        </>
      )}
    </main>
  )
}
