import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMealDraft } from '../../context/MealDraft.jsx'
import { Camera, Image as ImageIcon, RefreshCw, Sun, Maximize, ArrowDownToLine } from 'lucide-react'
import { LADO_FOTO, normalizarFoto } from '../../lib/imagen.js'
import './meal.css'

// La foto se convierte a JPEG 640×640 antes de subirla, así que se acepta cualquier imagen que el navegador
// pueda leer. El límite de peso del original solo evita agotar la memoria del dispositivo.
const MAX_MB = 25
const ACEPTA = 'image/*'

const CONSEJOS = [
  [Sun, 'Buena luz', 'De preferencia luz natural y sin sombras fuertes.'],
  [Maximize, 'Plato completo', 'Que se vea toda la comida, sin cortar los bordes.'],
  [ArrowDownToLine, 'Desde arriba', 'Toma la foto de frente al plato, no de lado.'],
]

export default function Captura() {
  const nav = useNavigate()
  const { foto, fotoUrl, setFoto } = useMealDraft()
  const [err, setErr] = useState('')
  const [arrastrando, setArrastrando] = useState(false)
  const [procesando, setProcesando] = useState(false)
  const [aviso, setAviso] = useState('')

  async function usar(f) {
    if (!f) return
    if (f.type && !f.type.startsWith('image/')) return setErr('El archivo debe ser una imagen.')
    if (f.size > MAX_MB * 1024 * 1024) return setErr(`La imagen pesa más de ${MAX_MB} MB. Elige una más ligera.`)
    setErr(''); setAviso(''); setProcesando(true)
    try {
      const { file, original } = await normalizarFoto(f)
      setFoto(file)
      const lado = Math.min(original.w, original.h)
      if (original.w !== original.h) setAviso('Recortamos la foto en cuadrado, al centro. Si algo quedó fuera, toma otra con el plato centrado.')
      else if (lado < LADO_FOTO) setAviso('La foto es pequeña; la ampliamos, pero una de mayor resolución da mejor estimación.')
    } catch {
      setErr('No pudimos leer la imagen. Prueba con otra foto (JPG, PNG o WebP).')
    } finally {
      setProcesando(false)
    }
  }

  function pick(e) {
    const f = e.target.files?.[0]
    e.target.value = ''
    usar(f)
  }

  function soltar(e) {
    e.preventDefault()
    setArrastrando(false)
    usar(e.dataTransfer.files?.[0])
  }

  return (
    <main className="page narrow cap">
      <Link className="det-volver" to="/comidas/nueva">← Cambiar forma de registro</Link>
      <header>
        <h1>Foto de tu comida</h1>
        <p className="hint">Toma una foto o elige una de tu galería. Después revisas lo que estimamos.</p>
      </header>

      <div
        className={`cap-zona${fotoUrl ? ' con-foto' : ''}${arrastrando ? ' arrastrando' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setArrastrando(true) }}
        onDragLeave={() => setArrastrando(false)}
        onDrop={soltar}
      >
        {procesando ? (
          <div className="cap-vacia" role="status">
            <span className="cap-ico girando" aria-hidden="true"><RefreshCw size={28} /></span>
            <b>Preparando la foto…</b>
          </div>
        ) : fotoUrl ? (
          <>
            <img src={fotoUrl} alt="Vista previa de tu comida" />
            <label className="cap-cambiar">
              <RefreshCw size={16} aria-hidden="true" /> Cambiar foto
              <input type="file" accept={ACEPTA} onChange={pick} hidden />
            </label>
          </>
        ) : (
          <label className="cap-vacia">
            <span className="cap-ico" aria-hidden="true"><Camera size={30} /></span>
            <b>Agrega la foto de tu plato</b>
            <small>Arrástrala aquí o elige una opción de abajo. La ajustamos a {LADO_FOTO}×{LADO_FOTO} px automáticamente.</small>
            <input type="file" accept={ACEPTA} onChange={pick} hidden />
          </label>
        )}
      </div>

      {err && <p className="err box" role="alert">{err}</p>}
      {aviso && !err && <p className="cap-aviso" role="status">{aviso}</p>}

      {!fotoUrl && (
        <div className="cap-btns">
          <label className="btn">
            <Camera size={18} aria-hidden="true" /> Tomar foto
            <input type="file" accept={ACEPTA} capture="environment" onChange={pick} hidden />
          </label>
          <label className="btn">
            <ImageIcon size={18} aria-hidden="true" /> Elegir de galería
            <input type="file" accept={ACEPTA} onChange={pick} hidden />
          </label>
        </div>
      )}

      <ul className="cap-consejos" aria-label="Consejos para una mejor estimación">
        {CONSEJOS.map(([Icono, titulo, texto]) => (
          <li key={titulo}>
            <span aria-hidden="true"><Icono size={18} /></span>
            <div><b>{titulo}</b><small>{texto}</small></div>
          </li>
        ))}
      </ul>

      <button type="button" className="btn p cap-usar" disabled={!foto || procesando} onClick={() => nav('/comidas/nueva/analizando')}>
        {foto ? 'Analizar esta foto' : 'Agrega una foto para continuar'}
      </button>
    </main>
  )
}
