import { Camera, Footprints, ShieldCheck } from 'lucide-react'
import Orb from './Orb.jsx'
import './auth.css'

const PUNTOS = [
  [Camera, 'Registra con una foto', 'La IA estima las calorías de tu plato y tú revisas antes de guardar.'],
  [Footprints, 'Equilibra moviéndote', 'Te sugerimos actividades según tu perfil y las que prefieres.'],
  [ShieldCheck, 'Tus datos son tuyos', 'Puedes exportarlos o borrar tu cuenta cuando quieras.'],
]

export default function AuthShell({ title, sub, children, foot }) {
  return (
    <main className="auth">
      <div className="auth-wrap">
        <aside className="auth-lado" aria-hidden="true">
          <Orb size={48} />
          <h2>Sabe lo que comes.<em>Equilíbralo moviéndote.</em></h2>
          <ul>
            {PUNTOS.map(([Icono, titulo, texto]) => (
              <li key={titulo}>
                <span><Icono size={18} /></span>
                <div><b>{titulo}</b><small>{texto}</small></div>
              </li>
            ))}
          </ul>
        </aside>
        <div className="auth-card">
          <header className="auth-head">
            <h1>{title}</h1>
            {sub && <p className="sub">{sub}</p>}
          </header>
          {children}
          {foot && <p className="foot">{foot}</p>}
        </div>
      </div>
    </main>
  )
}
