import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Footprints, Bike, Flame, Check, Search, X, Info, Star } from 'lucide-react'
import { api } from '../../lib/api.js'
import { userApi } from '../../lib/userApi.js'
import SubPage from './SubPage.jsx'
import s from './Ajustes.module.css'
import a from './Actividades.module.css'

const MAX = 10 // límite del backend (PreferenciasSerializer.actividad_ids max_length)

const GRUPOS = [
  { k: 'ligera', titulo: 'Ligeras', texto: 'Menos de 3 MET. Para moverte sin cansarte.', Icono: Footprints },
  { k: 'moderada', titulo: 'Moderadas', texto: 'De 3 a 6 MET. Aceleran la respiración.', Icono: Bike },
  { k: 'vigorosa', titulo: 'Vigorosas', texto: '6 MET o más. Exigen un esfuerzo alto.', Icono: Flame },
]
// Con estos niveles el backend solo recomienda ligeras y moderadas (dominio/recomendacion.py).
const SIN_VIGOROSAS = { sedentario: 'sedentario', ligero: 'ligero' }

const normal = (t) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
const iguales = (x, y) => x.length === y.length && x.every((id) => y.includes(id))

function Cargando() {
  return (
    <div className={a.skel} role="status" aria-label="Cargando actividades">
      {[0, 1, 2].map((n) => (
        <section key={n} className={s.card}>
          <span className={a.skelLinea} style={{ width: '40%' }} />
          <div className={a.grid}>{[0, 1, 2, 3].map((m) => <span key={m} className={a.skelItem} />)}</div>
        </section>
      ))}
    </div>
  )
}

export default function Actividades() {
  const [list, setList] = useState(null)
  const [guardadas, setGuardadas] = useState([])
  const [sel, setSel] = useState([])
  const [nivel, setNivel] = useState(null)
  const [state, setState] = useState('loading')
  const [intento, setIntento] = useState(0)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')
  const [q, setQ] = useState('')

  useEffect(() => {
    setState('loading')
    Promise.all([api.getActividades(), userApi.getPreferencias(), userApi.getPerfil().catch(() => null)])
      .then(([cat, pref, perfil]) => {
        setList(cat)
        const ids = (pref.actividades || []).filter((id) => cat.some((x) => x.id === id))
        setGuardadas(ids); setSel(ids)
        setNivel(perfil?.nivel_actividad ?? null)
        setState('ok')
      })
      .catch(() => setState('error'))
  }, [intento])

  const porId = useMemo(() => new Map((list || []).map((x) => [x.id, x])), [list])
  const sucio = !iguales(sel, guardadas)
  const lleno = sel.length >= MAX
  const filtro = normal(q.trim())

  const toggle = (id) => {
    setMsg('')
    setSel((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length >= MAX ? p : [...p, id]))
  }

  async function save() {
    setBusy(true); setMsg('')
    try {
      await userApi.savePreferencias(sel)
      setGuardadas(sel); setMsg('ok')
    } catch {
      setMsg('error')
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    if (msg !== 'ok') return
    const t = setTimeout(() => setMsg(''), 3500)
    return () => clearTimeout(t)
  }, [msg])

  return (
    <SubPage title="Actividades preferidas" desc="Elige las que disfrutas. Las ponemos primero cuando te sugerimos cómo equilibrar una comida. Es opcional.">
      {state === 'loading' && <Cargando />}

      {state === 'error' && (
        <section className={`${s.card} ${a.estado}`} role="alert">
          <p>No pudimos cargar las actividades.</p>
          <button type="button" className={s.btn} onClick={() => setIntento((n) => n + 1)}>Reintentar</button>
        </section>
      )}

      {state === 'ok' && list.length === 0 && (
        <section className={`${s.card} ${a.estado}`}><p>Todavía no hay actividades en el catálogo.</p></section>
      )}

      {state === 'ok' && list.length > 0 && (
        <>
          <section className={`${s.card} ${a.resumen}`} aria-label="Tus actividades elegidas">
            <div className={a.resumenTop}>
              <div>
                <b>{sel.length === 0 ? 'Aún no eliges ninguna' : `${sel.length} de ${MAX} elegidas`}</b>
                <small>{lleno ? 'Llegaste al máximo. Quita una para elegir otra.' : `Puedes elegir hasta ${MAX}.`}</small>
              </div>
              <span className={a.contador} aria-hidden="true">
                <svg viewBox="0 0 36 36"><circle cx="18" cy="18" r="15.5" /><circle cx="18" cy="18" r="15.5" className={a.contadorVal} style={{ strokeDasharray: `${(sel.length / MAX) * 97.4} 97.4` }} /></svg>
                <i>{sel.length}</i>
              </span>
            </div>
            {sel.length > 0 ? (
              <ul className={a.elegidas}>
                {sel.map((id) => (
                  <li key={id}>
                    <button type="button" onClick={() => toggle(id)} aria-label={`Quitar ${porId.get(id)?.nombre}`}>
                      <Star size={13} aria-hidden="true" /> {porId.get(id)?.nombre} <X size={14} aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className={a.vacio}>Si no eliges, te sugerimos las que más energía usan para tu perfil.</p>
            )}
          </section>

          <label className={a.buscar}>
            <Search size={18} aria-hidden="true" />
            <input type="search" placeholder="Buscar actividad (ej. caminar, nadar)" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Buscar actividad" />
            {q && <button type="button" onClick={() => setQ('')} aria-label="Limpiar búsqueda"><X size={16} /></button>}
          </label>

          {GRUPOS.map(({ k, titulo, texto, Icono }) => {
            const items = list.filter((x) => x.intensidad === k && (!filtro || normal(x.nombre).includes(filtro)))
            if (!items.length) return null
            const elegidas = items.filter((x) => sel.includes(x.id)).length
            const noAplica = k === 'vigorosa' && SIN_VIGOROSAS[nivel]
            return (
              <section key={k} className={`${s.card} ${a.grupo} ${a[k]}`} aria-labelledby={`g-${k}`}>
                <header className={a.grupoHead}>
                  <span className={a.grupoIco} aria-hidden="true"><Icono size={20} /></span>
                  <div>
                    <h2 id={`g-${k}`}>{titulo}</h2>
                    <small>{texto}</small>
                  </div>
                  {elegidas > 0 && <span className={a.grupoCuenta}>{elegidas} elegida{elegidas === 1 ? '' : 's'}</span>}
                </header>
                {noAplica && (
                  <p className={a.nota}>
                    <Info size={15} aria-hidden="true" />
                    <span>Con tu nivel de actividad ({noAplica}) no te sugerimos actividades vigorosas, aunque las marques. Puedes cambiar tu nivel en <Link to="/ajustes/perfil">Perfil</Link>.</span>
                  </p>
                )}
                <div className={a.grid}>
                  {items.map((x) => {
                    const on = sel.includes(x.id)
                    return (
                      <button key={x.id} type="button" className={a.item} aria-pressed={on} disabled={!on && lleno} onClick={() => toggle(x.id)}>
                        <span className={a.check} aria-hidden="true">{on && <Check size={14} strokeWidth={3} />}</span>
                        <span className={a.itemTxt}>
                          <b>{x.nombre}</b>
                          <small>{x.met.toLocaleString('es-MX', { maximumFractionDigits: 1 })} MET</small>
                        </span>
                      </button>
                    )
                  })}
                </div>
              </section>
            )
          })}

          {filtro && !list.some((x) => normal(x.nombre).includes(filtro)) && (
            <section className={`${s.card} ${a.estado}`}><p>No hay actividades que coincidan con «{q.trim()}».</p></section>
          )}

          <p className={a.ayuda}>MET: cuántas veces más energía que en reposo usa la actividad. A más MET, menos minutos para equilibrar la misma comida.</p>

          {(sucio || msg) && (
            <div className={a.barra} role="region" aria-label="Guardar cambios">
              {msg === 'ok' && <span className={a.ok} role="status"><Check size={16} aria-hidden="true" /> Preferencias guardadas</span>}
              {msg === 'error' && <span className={a.error} role="alert">No pudimos guardar. Inténtalo de nuevo.</span>}
              {!msg && <span className={a.pendiente}><span className={a.largo}>Tienes cambios </span>sin guardar</span>}
              {sucio && (
                <div className={a.barraBtns}>
                  <button type="button" className={s.btn} onClick={() => { setSel(guardadas); setMsg('') }} disabled={busy}>Descartar</button>
                  <button type="button" className={`${s.btn} ${s.btnP}`} onClick={save} disabled={busy}>{busy ? 'Guardando…' : 'Guardar'}</button>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </SubPage>
  )
}
