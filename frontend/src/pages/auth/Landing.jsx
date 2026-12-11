import { Camera, Flame, Footprints } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import Orb from '../../components/Orb.jsx'

// Constantes estáticas fuera del componente para evitar recrearlas en cada render
const FEATURES = [
  { icon: <Flame size={20} aria-hidden="true" />, title: 'Calorías del día', desc: 'Registra lo que comes y compáralo con tu gasto estimado.' },
  { icon: <Camera size={20} aria-hidden="true" />, title: 'Registro con foto', desc: 'Fotografía tu plato y revisa la estimación antes de confirmarla.' },
  { icon: <Footprints size={20} aria-hidden="true" />, title: 'Actividad recomendada', desc: 'Sugerencias para equilibrar cada comida según tus preferencias.' },
]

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

  const bmr = 10 * weight + 6.25 * height - 5 * age + (form.sex === 'm' ? 5 : -161)
  const kcal = weight > 0 && height > 0 && age > 0 && bmr > 0
    ? Math.round((bmr * activity) / 10) * 10
    : 0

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
      <section className="wrap cards" id="funciones">
        {FEATURES.map(({ icon, title, desc }) => (
          <article className="card" key={title}>
            <span className="ico">{icon}</span>
            <h3>{title}</h3>
            <p>{desc}</p>
          </article>
        ))}
        <article className="card ai">
          <Orb size={40} />
          <h3>Asistente de IA</h3>
          <p>Resuelve tus dudas sobre cómo usar la app, en cualquier momento.</p>
          <div className="bubble">¿Cómo registro una comida con foto?</div>
          <div className="bubble bot">Toca «Registrar comida», elige «Con una foto» y revisa la estimación antes de guardar.</div>
        </article>
      </section>

      {/* Sección de Calculadora Interactiva */}
      <section className="wrap" id="calculadora">
        <h2>Calcula tu gasto diario</h2>
        <p className="lead">Cuántas calorías usa tu cuerpo en un día normal, según tu perfil y tu actividad.</p>
        <div className="calc">
          <form className="panel f" onSubmit={(e) => e.preventDefault()}>
            <label>
              Sexo
              <select value={form.sex} onChange={handleChange('sex')}>
                <option value="m">Hombre</option>
                <option value="f">Mujer</option>
              </select>
            </label>
            <label>
              Edad
              <input type="number" min="18" max="100" value={form.age} onChange={handleChange('age')} />
            </label>
            <label>
              Peso (kg)
              <input type="number" min="30" max="300" value={form.w} onChange={handleChange('w')} />
            </label>
            <label>
              Estatura (cm)
              <input type="number" min="120" max="230" value={form.h} onChange={handleChange('h')} />
            </label>
            <label className="full">
              Actividad
              <select value={form.act} onChange={handleChange('act')}>
                <option value="1.2">Sedentaria</option>
                <option value="1.375">Ligera</option>
                <option value="1.55">Moderada</option>
                <option value="1.725">Alta</option>
              </select>
            </label>
          </form>
          
          <div className="panel res">
            <small>Tu gasto estimado al día</small>
            <div className="big">{kcal ? `~${kcal.toLocaleString('es-MX')}` : '—'}</div>
            <small>kcal para mantener tu peso. Es una estimación general, no una meta ni un plan de alimentación; para eso consulta a un profesional de la salud.</small>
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