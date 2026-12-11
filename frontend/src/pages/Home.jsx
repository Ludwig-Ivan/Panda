import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import ImgSlot from '../components/ImgSlot.jsx'
import ComidaCard, { ComidaLista, ComidasCargando, ComidasVacio } from '../components/ComidaCard.jsx'
import { mealsApi } from '../lib/mealsApi.js'
import { userApi } from '../lib/userApi.js'
import s from './Home.module.css'
import { 
  ArrowDown, ArrowRight, ArrowUp, Calendar, Camera, 
  ChevronLeft, ChevronRight, Droplet, Drumstick, Heart, Minus, 
  Flame, Footprints, Lightbulb, Pencil, Plus, Target, 
  TrendingDown, Utensils, Wheat 
} from 'lucide-react'

// Imágenes estáticas directas desde assets
import panda1 from '../assets/img/banner.png'
import panda2 from '../assets/img/panel-lateral.png'

const VASO_ML = 250
const AGUA_TOPE = 6000 // solo evita registros absurdos por error; no es un límite recomendado
// Referencia orientativa de agua al día (~33 ml por kg, redondeada a vasos). Sin peso: 2 L.
function referenciaAgua(pesoKg) {
  const peso = Number(pesoKg)
  if (!(peso > 0)) return 2000
  return Math.min(Math.max(Math.round((peso * 33) / VASO_ML) * VASO_ML, 1500), 4000)
}
// Estima el gasto energético diario (mantenimiento) con Mifflin-St Jeor × factor de actividad.
// Es una referencia aproximada, NO una meta: el sistema aún no guarda objetivos (N-08 pendiente).
function calcularGastoKcal(perfil) {
  const peso = Number(perfil.peso_kg)
  const estatura = Number(perfil.estatura_cm)
  const edad = Number(perfil.edad)

  const factores = {
    sedentario: 1.2,
    ligero: 1.375,
    moderado: 1.55,
    alto: 1.725,
  }

  const factor = factores[perfil.nivel_actividad] || 1.2

  let ajusteSexo = 0

  if (perfil.sexo === 'masculino') {
    ajusteSexo = 5
  } else if (perfil.sexo === 'femenino') {
    ajusteSexo = -161
  } else {
    ajusteSexo = -78
  }

  if (!(peso > 0 && estatura > 0 && edad > 0)) return null
  const metabolismoBasal =
    10 * peso + 6.25 * estatura - 5 * edad + ajusteSexo

  // Redondeo a decenas: el cálculo no tiene más precisión que eso.
  return Math.round((metabolismoBasal * factor) / 10) * 10
}
const TIPS = [
  'Mantén una buena hidratación. El agua te ayuda a sentirte más lleno y mejora tu rendimiento.',
  'Incluye proteína en cada comida: te ayuda a sentirte satisfecho por más tiempo.',
  'Registra tus comidas en el momento: es más fácil recordar las porciones.',
  'Dormir bien ayuda a regular el hambre y mejora tus resultados.',
]

// Hidratación guardada solo en este dispositivo (aún no existe tabla en la base de datos).
function keyAgua(usuarioId) {
  return `panda_agua_${usuarioId}_${new Date().toDateString()}`
}

function useAgua(usuarioId) {
  const [v, setV] = useState(0)

  useEffect(() => {
    if (!usuarioId) {
      setV(0)
      return
    }

    try {
      setV(Number(localStorage.getItem(keyAgua(usuarioId))) || 0)
    } catch {
      setV(0)
    }
  }, [usuarioId])

  const add = (ml) => {
    if (!usuarioId) return

    setV((actual) => {
      const nuevo = Math.min(Math.max(actual + ml, 0), AGUA_TOPE)

      try {
        localStorage.setItem(keyAgua(usuarioId), String(nuevo))
      } catch {
        // Sin almacenamiento
      }

      return nuevo
    })
  }

  return [v, add]
}

function Chart({ data }) {
  if (data.length < 2) return null
  const W = 320, H = 170, L = 30, R = 12, T = 12, B = 28
  const vals = data.map((d) => d.v)
  const min = Math.floor(Math.min(...vals) - 1), max = Math.ceil(Math.max(...vals) + 1)
  const x = (i) => L + (i * (W - L - R)) / (data.length - 1)
  const y = (v) => T + ((max - v) / (max - min)) * (H - T - B)
  const pts = data.map((p, i) => `${x(i)},${y(p.v)}`).join(' ')
  
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className={s.chart} role="img" aria-label="Gráfica de peso de la semana">
      {[min, Math.round((min + max) / 2), max].map((g) => (
        <g key={g}>
          <line x1={L} x2={W - R} y1={y(g)} y2={y(g)} stroke="#2e2622" />
          <text x="2" y={y(g) + 3}>{g}</text>
        </g>
      ))}
      <polygon points={`${x(0)},${H - B} ${pts} ${x(data.length - 1)},${H - B}`} fill="#f9731622" />
      <polyline points={pts} fill="none" stroke="#f97316" strokeWidth="2" />
      {data.map((p, i) => (
        <g key={p.d}>
          <circle cx={x(i)} cy={y(p.v)} r="3.5" fill="#f97316">
            <title>{p.d}: {p.v} kg</title>
          </circle>
          <text x={x(i) - 8} y={H - 8}>{p.d}</text>
        </g>
      ))}
    </svg>
  )
}

export default function Home() {
  const [h, setH] = useState(null)
  const [failed, setFailed] = useState(false)
  const [tip, setTip] = useState(0)
  const [usuarioId, setUsuarioId] = useState(null)
  const [agua, addAgua] = useAgua(usuarioId)
  const [pesoKg, setPesoKg] = useState(null)
  const [preferidas, setPreferidas] = useState(null)
  const [gastoKcal, setGastoKcal] = useState(undefined) // undefined: cargando · null: sin datos

  useEffect(() => {
    userApi.getCuenta()
      .then((cuenta) => setUsuarioId(cuenta.id))
      .catch(() => {})
  }, [])

  useEffect(() => { 
    mealsApi.getHoy().then(setH).catch(() => setFailed(true)) 
  }, [])

  useEffect(() => {
    userApi.getPerfil()
      .then((perfil) => {
        setPesoKg(perfil.peso_kg)
        setGastoKcal(calcularGastoKcal(perfil))
      })
      .catch(() => setGastoKcal(null))
  }, [])

  useEffect(() => {
    userApi.getPreferencias()
      .then((p) => setPreferidas(p.actividades.length))
      .catch(() => {})
  }, [])

  const fecha = new Date().toLocaleDateString('es-MX', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })

  // Solo cuentan las comidas confirmadas; los borradores aún pueden cambiar o descartarse.
  const confirmadas = h ? h.comidas.filter((c) => c.estado === 'confirmada') : []
  const total = confirmadas.reduce((a, c) => a + c.kcal, 0)
  const borradores = h ? h.comidas.length - confirmadas.length : 0

  const hasGasto = Number(gastoKcal) > 0
  const diferencia = hasGasto ? gastoKcal - total : null
  const porcentajeKcal = hasGasto
    ? Math.min(total / gastoKcal, 1)
    : 0

  const o = h?.objetivo
  const span = o ? o.peso_inicial - o.peso_meta : 0
  const progreso = o && span > 0 ? Math.max(0, Math.min(1, (o.peso_inicial - o.peso_actual) / span)) : 0
  const semana = h?.peso_semana
  const delta = semana?.length > 1 ? (semana[semana.length - 1].v - semana[0].v).toFixed(1) : null

  const aguaRef = referenciaAgua(pesoKg)

  // Movimiento para equilibrar el día: la actividad principal que el backend recomendó para cada comida
  // confirmada. Los minutos de una misma actividad se suman (el gasto es proporcional al tiempo).
  const conActividad = confirmadas.filter((c) => c.actividad_principal?.duracion_min > 0)
  const porActividad = [...conActividad.reduce((m, c) => {
    const { nombre, duracion_min } = c.actividad_principal
    const g = m.get(nombre) || { nombre, min: 0, n: 0 }
    g.min += duracion_min; g.n += 1
    return m.set(nombre, g)
  }, new Map()).values()].sort((x, y) => y.n - x.n || y.min - x.min)
  const ultimaConActividad = conActividad.reduce((u, c) => (!u || new Date(c.consumida_at) > new Date(u.consumida_at) ? c : u), null)
  const minutos = (n) => (n >= 60 ? `${Math.floor(n / 60)} h${n % 60 ? ` ${n % 60} min` : ''}` : `${n} min`)

  return (
    <main className={s.home}>
      <header className={s.head}>
        <div>
          <h1>¡Hola!</h1>
          <p className={s.sub}>{h && h.comidas.length ? 'Cada registro te acerca a tus objetivos.' : 'Empieza registrando tu primera comida de hoy.'}</p>
        </div>
        <div className={s.dateBox}>
          <div><b className={s.date}><Calendar size={20} aria-hidden="true" />{fecha}</b></div>
          <ImgSlot className={s.mascot} src={panda1} w={120} h={90} label="Panda saludo" alt="" />
        </div>
      </header>

      {failed && <p className={s.error} role="alert">No pudimos cargar tu resumen. Inténtalo de nuevo más tarde.</p>}

      <div className={s.dash}>
        <div className={s.mainCol}>
          <div className={s.topRow}>
            <section className={`${s.card} ${s.dark} ${s.kcal}`} aria-label="Calorías de hoy">
              <div className={s.ring}>
                <svg viewBox="0 0 120 120" aria-hidden="true">
                  <circle className={s.trk} cx="60" cy="60" r="52" />
                  <circle className={s.fill} cx="60" cy="60" r="52" style={{ strokeDashoffset: 326.7 * (1 - porcentajeKcal) }} />
                </svg>
                      <div className={s.ringTxt}>
                        <b>{total.toLocaleString('es-MX')}</b>
                        <span>kcal</span>
                        <small>{hasGasto ? `de ~${gastoKcal.toLocaleString('es-MX')}` : 'consumidas'}</small>
                      </div>            
                    </div>
              <div className={s.kcalInfo}>
                <h2><Flame size={20} aria-hidden="true" /> Calorías de hoy</h2>
                  <p>
                    {!h || gastoKcal === undefined
                      ? 'Cargando…'
                      : !hasGasto
                        ? <>Llevas <b>{total.toLocaleString('es-MX')} kcal</b>. <Link className={s.kcalLink} to="/ajustes/perfil">Completa tu perfil</Link> para estimar tu gasto del día.</>
                        : diferencia > 0
                          ? <>Te faltan <b>~{diferencia.toLocaleString('es-MX')} kcal</b> para igualar tu gasto estimado.</>
                          : diferencia === 0
                            ? 'Vas a la par de tu gasto estimado.'
                            : <>Llevas <b>~{(-diferencia).toLocaleString('es-MX')} kcal</b> por encima de tu gasto estimado.</>}
                  </p>
                  <div className={s.barDark}>
                    <i style={{ width: `${porcentajeKcal * 100}%` }} />
                  </div>
                  {hasGasto && (
                    <small className={s.kcalNota}>
                      Gasto estimado para mantener tu peso, según tu perfil y tu nivel de actividad. Es aproximado, no una meta.
                    </small>
                  )}
                  {borradores > 0 && (
                    <small className={s.kcalNota}>
                      {borradores === 1
                        ? '1 comida en borrador no se cuenta hasta que la confirmes.'
                        : `${borradores} comidas en borrador no se cuentan hasta que las confirmes.`}
                    </small>
                  )}
              </div>
            </section>

            {h?.macros && (
              <section className={s.card} aria-label="Macros">
                <h2>Macros</h2>
                {[['p', 'Proteínas', <Drumstick size={20} aria-hidden="true" />], ['c', 'Carbohidratos', <Wheat size={20} aria-hidden="true" />], ['g', 'Grasas', <Droplet size={20} aria-hidden="true" />]].map(([k, n, ic]) => (
                  <div className={s.macro} key={k}>
                    <span className={s.macroIco} aria-hidden="true">{ic}</span><span>{n}</span>
                    <span>{h.macros.consumido[k]} g / {h.macros.meta[k]} g</span>
                    <div className={s.bar}><i style={{ width: `${Math.min((h.macros.consumido[k] / h.macros.meta[k]) * 100, 100)}%` }} /></div>
                  </div>
                ))}
              </section>
            )}
          </div>

          <section className={s.card} aria-label="Comidas de hoy">
            <div className={s.rowBetween}>
              <h2><Utensils size={20} aria-hidden="true" /> Comidas de hoy</h2>
              <Link className={s.link} to="/historial">Ver todas <ArrowRight size={20} aria-hidden="true" /></Link>
            </div>
            {!h && !failed && <ComidasCargando />}
            {h && h.comidas.length === 0 && (
              <ComidasVacio titulo="Aún no registras comidas hoy." texto="Toma una foto de tu plato y Panda estima las calorías por ti." />
            )}
            {h?.comidas.length > 0 && (
              <ComidaLista>
                {[...h.comidas]
                  .sort((a, b) => new Date(b.consumida_at) - new Date(a.consumida_at))
                  .map((c) => <ComidaCard key={c.id} comida={c} />)}
              </ComidaLista>
            )}
            <div className={s.actions}>
              <Link className={s.primary} to="/comidas/nueva"><b><Plus size={20} aria-hidden="true" /> Registrar comida</b><small>Añade lo que comiste con una foto, texto o de forma manual</small></Link>
              <Link className={s.ghost} to="/comidas/nueva/foto"><b><Camera size={20} aria-hidden="true" /> Escanear alimento</b><small>Usa la cámara para un registro rápido</small></Link>
            </div>
          </section>

          <div className={s.trio}>
            <div className={s.mini}>
              <span className={s.miniIco} aria-hidden="true"><Droplet size={20} aria-hidden="true" /></span>
              <div>
                <b>Hidratación</b>
                <small title="Referencia orientativa según tu peso (unos 33 ml por kg); no es una meta.">{(agua / 1000).toLocaleString('es-MX', { maximumFractionDigits: 2 })} L de ~{(aguaRef / 1000).toLocaleString('es-MX', { maximumFractionDigits: 2 })} L</small>
                <div className={s.bar}><i style={{ width: `${Math.min(agua / aguaRef, 1) * 100}%` }} /></div>
              </div>
              <div className={s.aguaBtns}>
                <button type="button" className={s.round} onClick={() => addAgua(-VASO_ML)} disabled={agua <= 0} aria-label="Quitar un vaso de 250 mililitros"><Minus size={18} aria-hidden="true" /></button>
                <button type="button" className={s.round} onClick={() => addAgua(VASO_ML)} disabled={agua >= AGUA_TOPE} aria-label="Añadir un vaso de 250 mililitros"><Plus size={18} aria-hidden="true" /></button>
              </div>
            </div>

            {ultimaConActividad ? (
              <Link className={`${s.mini} ${s.miniLink}`} to={`/comidas/${ultimaConActividad.id}/actividad`}>
                <span className={s.miniIco} aria-hidden="true"><Footprints size={20} aria-hidden="true" /></span>
                <div>
                  <b>Movimiento de hoy</b>
                  {porActividad.length === 1 ? (
                    <small>~{minutos(porActividad[0].min)} de {porActividad[0].nombre.toLowerCase()} equilibran {conActividad.length === 1 ? 'tu comida' : `tus ${conActividad.length} comidas`}</small>
                  ) : (
                    <small>{porActividad.slice(0, 2).map((g) => `${g.nombre} ${minutos(g.min)}`).join(' + ')}{porActividad.length > 2 ? ` + ${porActividad.length - 2} más` : ''} equilibran tus {conActividad.length} comidas</small>
                  )}
                </div>
                <ChevronRight size={18} className={s.miniChev} aria-hidden="true" />
              </Link>
            ) : (
              <div className={s.mini}>
                <span className={s.miniIco} aria-hidden="true"><Footprints size={20} aria-hidden="true" /></span>
                <div>
                  <b>Movimiento de hoy</b>
                  <small>{confirmadas.length
                    ? 'No encontramos actividades que encajen con tu perfil. Cualquier movimiento ligero suma.'
                    : 'Confirma una comida para ver cuánto movimiento la equilibra.'}</small>
                </div>
              </div>
            )}

            <Link className={`${s.mini} ${s.miniLink}`} to="/ajustes/actividades">
              <span className={s.miniIco} aria-hidden="true"><Heart size={20} aria-hidden="true" /></span>
              <div>
                <b>Actividades preferidas</b>
                <small>{preferidas ? `${preferidas} elegida${preferidas === 1 ? '' : 's'} · van primero en tus sugerencias` : 'Elige las que disfrutas para que te las sugiramos primero'}</small>
              </div>
              <ChevronRight size={18} className={s.miniChev} aria-hidden="true" />
            </Link>
          </div>
        </div>

        <aside className={s.sideCol}>
          {o && (
            <section className={s.goal} aria-label="Tu objetivo">
              <div className={s.goalHead}>
                <span aria-hidden="true"><Target size={20} aria-hidden="true" /></span>
                <div><small>Tu objetivo</small><h2>{o.tipo}</h2></div>
                <button type="button" className={s.edit} disabled aria-label="Editar objetivo (próximamente)"><Pencil size={20} aria-hidden="true" /></button>
              </div>
              <div className={s.goalNums}>
                <div><small>Meta de peso</small><b>{o.peso_meta} kg</b></div>
                <div><small>Peso actual</small><b>{o.peso_actual} kg</b></div>
              </div>
              <div>
                <small>Progreso</small>
                <div className={s.barLight}><i style={{ width: `${progreso * 100}%` }} /></div>
                <b className={s.goalDelta}>{(o.peso_actual - o.peso_inicial).toFixed(0)} kg</b>
              </div>
            </section>
          )}

          <section className={`${s.card} ${s.tips}`} aria-label="Consejos de hoy">
            <h2><Lightbulb size={20} aria-hidden="true" /> Consejos de hoy</h2>
            <div className={s.tipBody}>
              <button type="button" onClick={() => setTip((t) => (t + TIPS.length - 1) % TIPS.length)} aria-label="Consejo anterior"><ChevronLeft size={20} aria-hidden="true" /></button>
              <p aria-live="polite">{TIPS[tip]}</p>
              <button type="button" onClick={() => setTip((t) => (t + 1) % TIPS.length)} aria-label="Consejo siguiente"><ChevronRight size={20} aria-hidden="true" /></button>
            </div>
            <div className={s.dots}>{TIPS.map((_, i) => <i key={i} className={i === tip ? s.dotOn : ''} />)}</div>
          </section>

          <section className={`${s.card} ${s.dark} ${s.motto}`}>
            <p>Disciplina hoy, resultados mañana.</p>
            <ImgSlot className={s.mascot} src={panda2} w={150} h={110} label="Panda lema" alt="" />
          </section>
        </aside>
      </div>
    </main>
  )
}