import { Moon, Sun } from 'lucide-react'
import { useEffect, useState } from 'react'
import { alSistemaCambiar, elegirTema, temaActual } from '../lib/tema.js'
import './tema.css'

// Botón para alternar entre modo claro y oscuro. `oscura` = va sobre una barra oscura (cabecera de la app).
export default function TemaToggle({ oscura = false, className = '' }) {
  const [tema, setTema] = useState(temaActual)

  useEffect(() => {
    const actualizar = () => setTema(temaActual())
    window.addEventListener('panda:tema', actualizar)
    const quitar = alSistemaCambiar(actualizar)
    return () => { window.removeEventListener('panda:tema', actualizar); quitar() }
  }, [])

  const siguiente = tema === 'oscuro' ? 'claro' : 'oscuro'
  const texto = `Cambiar a modo ${siguiente}`
  return (
    <button
      type="button"
      className={`tema-btn${oscura ? ' sobre-oscuro' : ''} ${className}`}
      onClick={() => elegirTema(siguiente)}
      aria-label={texto}
      title={texto}
    >
      {tema === 'oscuro' ? <Sun size={19} aria-hidden="true" /> : <Moon size={19} aria-hidden="true" />}
    </button>
  )
}
