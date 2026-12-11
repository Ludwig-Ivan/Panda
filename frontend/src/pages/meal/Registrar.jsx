import { useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMealDraft } from '../../context/MealDraft.jsx'
import { Camera, ChevronRight, ListPlus, PenLine, Sparkles } from 'lucide-react'
import './meal.css'

const OPCIONES = [
  {
    origen: 'foto',
    to: '/comidas/nueva/foto',
    Icono: Camera,
    titulo: 'Con una foto',
    texto: 'Toma o sube una foto de tu plato. La IA estima las calorías y tú revisas el resultado.',
    pasos: ['Foto', 'Revisión', 'Guardar'],
    destacada: true,
  },
  {
    origen: 'texto',
    to: '/comidas/nueva/describir',
    Icono: PenLine,
    titulo: 'Describir con texto',
    texto: 'Escribe lo que comiste, por ejemplo «2 tacos de pollo y un agua de jamaica».',
    pasos: ['Descripción', 'Revisión', 'Guardar'],
  },
]

export default function Registrar() {
  const nav = useNavigate()
  const { reset } = useMealDraft()
  useEffect(() => { reset() }, [reset]) // empezar siempre con un borrador limpio

  const ir = (origen, to) => { reset(origen); nav(to) }

  return (
    <main className="page reg">
      <Link className="det-volver" to="/inicio">← Volver al inicio</Link>
      <header>
        <h1>Registrar comida</h1>
        <p className="hint">Elige cómo quieres añadirla. Siempre podrás revisar y ajustar antes de guardar.</p>
      </header>

      <div className="reg-opciones">
        {OPCIONES.map(({ origen, to, Icono, titulo, texto, pasos, destacada }) => (
          <button
            key={origen}
            type="button"
            className={`reg-opcion${destacada ? ' destacada' : ''}`}
            onClick={() => ir(origen, to)}
          >
            {destacada && <span className="reg-tag"><Sparkles size={13} aria-hidden="true" /> La más rápida</span>}
            <span className="reg-ico" aria-hidden="true"><Icono size={26} /></span>
            <span className="reg-txt">
              <b>{titulo}</b>
              <small>{texto}</small>
            </span>
            <span className="reg-pasos" aria-label={`Pasos: ${pasos.join(', ')}`}>
              {pasos.map((p, i) => <span key={p}><i>{i + 1}</i>{p}</span>)}
            </span>
            <span className="reg-ir" aria-hidden="true">Empezar <ChevronRight size={16} /></span>
          </button>
        ))}
      </div>

      <button type="button" className="reg-manual" onClick={() => ir('manual', '/comidas/nueva/revision')}>
        <span className="reg-ico sm" aria-hidden="true"><ListPlus size={20} /></span>
        <span className="reg-txt">
          <b>Agregar manualmente</b>
          <small>Escribe cada alimento con su porción y sus kcal por 100 g.</small>
        </span>
        <ChevronRight size={18} aria-hidden="true" />
      </button>
    </main>
  )
}
