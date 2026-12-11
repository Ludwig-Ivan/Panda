import { useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { EyeOff, Eye, AlertCircle, Info } from 'lucide-react'
import AuthShell from '../../components/AuthShell.jsx'
import Field from '../../components/Field.jsx'
import { api } from '../../lib/api.js'

function mensajeError(e) {
  if (e?.code === 'INVALID_CREDENTIALS' || e?.status === 401) return 'El correo o la contraseña no son correctos. Revisa e inténtalo de nuevo.'
  if (e?.status === 429) return e.message || 'Hiciste varios intentos seguidos. Espera un momento e inténtalo de nuevo.'
  if (!e?.status) return 'No pudimos conectar con el servidor. Revisa tu conexión e inténtalo de nuevo.'
  return 'No pudimos iniciar sesión. Inténtalo de nuevo en unos minutos.'
}

export default function Login() {
  const navigate = useNavigate()
  const location = useLocation()
  const desde = location.state?.from
  const [form, setForm] = useState({ email: '', password: '' })
  const [showPassword, setShowPassword] = useState(false)
  const [errors, setErrors] = useState({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const refs = { email: useRef(null), password: useRef(null) }

  const handleChange = (key) => (e) => {
    setForm((prev) => ({ ...prev, [key]: e.target.value }))
    setErrors((prev) => ({ ...prev, [key]: '' }))
    setError('')
  }

  async function handleSubmit(e) {
    e.preventDefault()
    const next = {}
    if (!form.email.trim()) next.email = 'Escribe tu correo.'
    if (!form.password) next.password = 'Escribe tu contraseña.'
    setErrors(next)
    const primero = Object.keys(next)[0]
    if (primero) return refs[primero].current?.focus()

    setBusy(true)
    setError('')
    try {
      await api.login({ email: form.email.trim().toLowerCase(), password: form.password })
      // Vuelve a la página que pidió iniciar sesión (solo rutas internas).
      navigate(typeof desde === 'string' && desde.startsWith('/') && !desde.startsWith('//') ? desde : '/inicio', { replace: true })
    } catch (err) {
      setError(mensajeError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell
      title="Bienvenido de nuevo"
      sub="Inicia sesión para ver tu día."
      foot={<>¿Aún no tienes cuenta? <Link to="/registro">Créala gratis</Link></>}
    >
      {desde && <p className="auth-aviso" role="status"><Info size={16} aria-hidden="true" /> Inicia sesión para continuar.</p>}
      <form onSubmit={handleSubmit} noValidate>
        <Field
          ref={refs.email}
          id="email"
          label="Correo electrónico"
          type="email"
          inputMode="email"
          autoComplete="email"
          placeholder="tucorreo@ejemplo.com"
          value={form.email}
          onChange={handleChange('email')}
          error={errors.email}
          disabled={busy}
          autoFocus
        />
        <Field
          ref={refs.password}
          id="password"
          label="Contraseña"
          type={showPassword ? 'text' : 'password'}
          autoComplete="current-password"
          value={form.password}
          onChange={handleChange('password')}
          error={errors.password}
          disabled={busy}
          hint={<Link className="field-link" to="/recuperar">¿Olvidaste tu contraseña?</Link>}
        >
          <button
            type="button"
            className="eye"
            onClick={() => setShowPassword((prev) => !prev)}
            aria-label={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
            aria-pressed={showPassword}
          >
            {showPassword ? <EyeOff size={19} aria-hidden="true" /> : <Eye size={19} aria-hidden="true" />}
          </button>
        </Field>

        {error && <p className="err box" role="alert"><AlertCircle size={16} aria-hidden="true" /> {error}</p>}

        <button className="btn p full" disabled={busy}>
          {busy && <span className="auth-spin" aria-hidden="true" />}
          {busy ? 'Entrando…' : 'Iniciar sesión'}
        </button>
      </form>
    </AuthShell>
  )
}
