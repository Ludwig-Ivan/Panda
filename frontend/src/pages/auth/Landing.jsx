import { Camera, Flame, Footprints, Heart } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import Orb from '../../components/Orb.jsx'
import './landing.css'

// Constantes estáticas fuera del componente para evitar recrearlas en cada render
const FEATURES = [
  {
    Icono: Flame, tono: 'naranja', title: 'Calorías del día', desc: 'Registra lo que comes y compáralo con tu gasto estimado.',
    demo: (
      <div className="lnd-demo lnd-kcal">
        <div><b>1,250</b><small>de ~2,250 kcal</small></div>
        <span className="lnd-barra"><i style={{ width: '56%' }} /></span>
      </div>
    ),
  },
  {
    Icono: Camera, tono: 'verde', title: 'Registro con foto', desc: 'Fotografía tu plato y revisa la estimación antes de confirmarla.',
    demo: (
      <ul className="lnd-demo lnd-items">
        <li><span>Arroz rojo</span><b>210 kcal</b></li>
        <li><span>Pollo asado</span><b>320 kcal</b></li>
      </ul>
    ),
  },
  {
    Icono: Footprints, tono: 'azul', title: 'Actividad recomendada', desc: 'Sugerencias para equilibrar cada comida según tus preferencias.',
    demo: (
      <div className="lnd-demo lnd-chips">
        <span><Heart size={11} aria-hidden="true" /> Caminar · 35 min</span>
        <span>Bailar · 25 min</span>
      </div>
    ),
  },
]

const ACTIVIDAD = [
  ['1.2', 'Sedentaria', 'Poco o nada de ejercicio'],
  ['1.375', 'Ligera', '1 a 3 días por semana'],
  ['1.55', 'Moderada', '3 a 5 días por semana'],
  ['1.725', 'Alta', '6 a 7 días por semana'],
]
const RANGOS = { age: [18, 100], w: [30, 300], h: [120, 230] }

const STEPS = [
  { title: 'Define tu perfil', desc: 'Indica tu edad, peso, estatura y nivel de actividad.' },
  { title: 'Registra tus comidas', desc: 'Con foto, texto o de forma manual; corriges lo que no sea exacto.' },
  { title: 'Sigue tu progreso', desc: 'Consulta tu historial y las recomendaciones de cada comida.' },
]

export default function Landing() {
  const [form, setForm] = useState({ sex: 'm', age: 25, w: 70, h: 170, act: 1.375 })

  // Manejador genérico de cambios para el formulario
  const handleChange = (field) => (e) => {
    const value = e.target.value
    setForm((prev) => ({ ...prev, [field]: value }))
  }

  // Gasto estimado para mantener el peso: Mifflin-St Jeor × factor de actividad, redondeado a decenas.
  // Es el mismo cálculo que muestra el inicio; no es una meta ni un plan (fuera del alcance del proyecto).
  const weight = Number(form.w)
  const height = Number(form.h)
  const age = Number(form.age)
  const activity = Number(form.act)

  const fuera = Object.entries(RANGOS).filter(([k, [min, max]]) => !(Number(form[k]) >= min && Number(form[k]) <= max)).map(([k]) => k)
  const bmr = 10 * weight + 6.25 * height - 5 * age + (form.sex === 'm' ? 5 : -161)
  const valido = fuera.length === 0 && bmr > 0
  const kcal = valido ? Math.round((bmr * activity) / 10) * 10 : 0
  const basal = valido ? Math.round(bmr / 10) * 10 : 0
  const pctBasal = valido ? Math.round((basal / kcal) * 100) : 0

  return (
    <main>
      {/* Sección Hero */}
      <section className="hero wrap">
        <h1>Sabe lo que comes.<em>Equilíbralo moviéndote.</em></h1>
        <div>
          <p>Toma una foto de tu plato: Panda estima sus calorías y te sugiere actividades para equilibrarlas.</p>
          <div className="cta">
            <Link className="btn p lg" to="/registro">Crear cuenta</Link>
            <a className="btn lg" href="#calculadora">Calcular mi gasto</a>
          </div>
        </div>
      </section>

      {/* Sección de Características / Funciones */}
      <section className="wrap lnd-cards" id="funciones">
        {FEATURES.map(({ Icono, tono, title, desc, demo }) => (
          <article className={`lnd-card ${tono}`} key={title}>
            <span className="lnd-ico" aria-hidden="true"><Icono size={22} /></span>
            <h3>{title}</h3>
            <p>{desc}</p>
            <div aria-hidden="true">{demo}</div>
          </article>
        ))}
        <article className="lnd-card lnd-ai">
          <Orb size={44} />
          <h3>Asistente de IA</h3>
          <p>Resuelve tus dudas sobre cómo usar la app, en cualquier momento.</p>
          <div className="lnd-demo lnd-chat" aria-hidden="true">
            <div className="bubble">¿Cómo registro una comida con foto?</div>
            <div className="bubble bot">Toca «Registrar comida» y elige «Con una foto».</div>
          </div>
        </article>
      </section>

      {/* Sección de Calculadora Interactiva */}
      <section className="wrap" id="calculadora">
        <h2>Calcula tu gasto diario</h2>
        <p className="lead">Cuántas calorías usa tu cuerpo en un día normal, según tu perfil y tu actividad.</p>
        <div className="lnd-calc">
          <form className="lnd-form" onSubmit={(e) => e.preventDefault()}>
            <fieldset className="lnd-sexo">
              <legend>Sexo</legend>
              {[['m', 'Hombre'], ['f', 'Mujer']].map(([v, t]) => (
                <label key={v} className={form.sex === v ? 'on' : ''}>
                  <input type="radio" name="sexo" value={v} checked={form.sex === v} onChange={handleChange('sex')} />
                  {t}
                </label>
              ))}
            </fieldset>

            <div className="lnd-nums">
              {[['age', 'Edad', 'años'], ['w', 'Peso', 'kg'], ['h', 'Estatura', 'cm']].map(([k, t, u]) => (
                <label key={k} className={fuera.includes(k) ? 'mal' : ''}>
                  {t}
                  <span className="lnd-unidad">
                    <input type="number" inputMode="decimal" min={RANGOS[k][0]} max={RANGOS[k][1]} value={form[k]} onChange={handleChange(k)} aria-invalid={fuera.includes(k)} />
                    <em>{u}</em>
                  </span>
                </label>
              ))}
            </div>

            <fieldset className="lnd-act">
              <legend>Actividad física</legend>
              {ACTIVIDAD.map(([v, t, d]) => (
                <label key={v} className={form.act === v || Number(form.act) === Number(v) ? 'on' : ''}>
                  <input type="radio" name="actividad" value={v} checked={Number(form.act) === Number(v)} onChange={handleChange('act')} />
                  <b>{t}</b>
                  <small>{d}</small>
                </label>
              ))}
            </fieldset>
          </form>

          <div className="lnd-res" aria-live="polite">
            <small>Tu gasto estimado al día</small>
            {valido ? (
              <>
                <div className="lnd-big">~{kcal.toLocaleString('es-MX')}<span>kcal</span></div>
                <div className="lnd-desglose">
                  <span className="lnd-barra2"><i style={{ width: `${pctBasal}%` }} /></span>
                  <div><span><i className="b" /> En reposo</span><b>~{basal.toLocaleString('es-MX')}</b></div>
                  <div><span><i className="a" /> Por tu actividad</span><b>+{(kcal - basal).toLocaleString('es-MX')}</b></div>
                </div>
              </>
            ) : (
              <div className="lnd-big vacio">—</div>
            )}
            {!valido && <p className="lnd-aviso">Revisa los datos: edad de 18 a 100 años, peso de 30 a 300 kg y estatura de 120 a 230 cm.</p>}
            <p className="lnd-nota">Es lo que tu cuerpo usa para mantener tu peso. Es una estimación general, no una meta ni un plan de alimentación; para eso consulta a un profesional de la salud.</p>
            <Link className="btn p" to="/registro">Crear cuenta y registrar mis comidas</Link>
          </div>
        </div>
      </section>

      {/* Sección de Pasos */}
      <section className="wrap" id="como">
        <h2>Empieza en tres pasos</h2>
        <div className="steps">
          {STEPS.map(({ title, desc }) => (
            <div className="step" key={title}>
              <h3>{title}</h3>
              <p>{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Sección Final / CTA */}
      <section className="wrap">
        <div className="join">
          <h2>Empieza hoy con Panda</h2>
          <p>Crea tu cuenta y registra tu primera comida en minutos.</p>
          <Link className="btn p lg" to="/registro">Crear cuenta</Link>
        </div>
      </section>
    </main>
  )
}