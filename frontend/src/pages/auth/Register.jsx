import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Eye, EyeOff, Check, Circle, AlertCircle } from 'lucide-react'
import AuthShell from '../../components/AuthShell.jsx'
import Field from '../../components/Field.jsx'
import { api } from '../../lib/api.js'
import { AVISOS, VERSION } from '../../data/avisos.js'

const TIPOS = Object.values(AVISOS).map((aviso) => aviso.tipo)
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

// Las mismas reglas que valida el backend (AUTH_PASSWORD_VALIDATORS). Las de contraseña común
// o parecida al correo solo las puede comprobar el servidor; su mensaje se muestra en el campo.
const REGLAS = [
  ['Al menos 8 caracteres', (p) => p.length >= 8],
  ['Una letra', (p) => /[A-Za-z]/.test(p)],
  ['Un número', (p) => /\d/.test(p)],
]

// details del backend: [{ field: 'password', message }]; los campos llegan en camelCase.
function erroresDeServidor(details = []) {
  const out = {}
  for (const d of details) {
    const campo = (d.field || '').split(/[.[]/)[0]
    const k = campo === 'mayorEdad' ? 'mayorEdad' : campo === 'consentimientos' ? 'consents' : campo
    if (['email', 'password', 'mayorEdad', 'consents'].includes(k)) out[k] = out[k] ? `${out[k]} ${d.message}` : d.message
  }
  return out
}

export default function Register() {
  const navigate = useNavigate()
  const [form, setForm] = useState({
    email: '',
    password: '',
    confirmPassword: '',
    mayorEdad: false,
    consents: Object.fromEntries(TIPOS.map((tipo) => [tipo, false])),
  })
  const [showPassword, setShowPassword] = useState(false)
  const [errors, setErrors] = useState({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const refs = { email: useRef(null), password: useRef(null), confirmPassword: useRef(null), mayorEdad: useRef(null), consents: useRef(null) }

  const handleChange = (key) => (e) => {
    const value = e.target.type === 'checkbox' ? e.target.checked : e.target.value
    setForm((prev) => ({ ...prev, [key]: value }))
    setErrors((prev) => ({ ...prev, [key]: '' }))
    setError('')
  }

  const toggleConsent = (tipo) => {
    setForm((prev) => ({ ...prev, consents: { ...prev.consents, [tipo]: !prev.consents[tipo] } }))
    setErrors((prev) => ({ ...prev, consents: '' }))
    setError('')
  }

  const reglas = REGLAS.map(([texto, ok]) => [texto, ok(form.password)])
  const coincide = form.confirmPassword && form.password === form.confirmPassword

  // El foco se aplica cuando los campos ya no están deshabilitados (tras la respuesta del servidor).
  const focoPendiente = useRef(null)
  const ORDEN = ['email', 'password', 'confirmPassword', 'mayorEdad', 'consents']
  function enfocar(next, despues = false) {
    const k = ORDEN.find((c) => next[c])
    if (!k) return
    if (despues) focoPendiente.current = k
    else refs[k].current?.focus()
  }
  useEffect(() => {
    if (!busy && focoPendiente.current) { refs[focoPendiente.current].current?.focus(); focoPendiente.current = null }
  }, [busy]) // eslint-disable-line react-hooks/exhaustive-deps

  function validate() {
    const next = {}
    if (!form.email.trim()) next.email = 'Escribe tu correo electrónico.'
    else if (!EMAIL_RE.test(form.email.trim())) next.email = 'Revisa el correo; parece incompleto (ej. nombre@correo.com).'
    if (!form.password) next.password = 'Escribe una contraseña.'
    else if (reglas.some(([, ok]) => !ok)) next.password = 'La contraseña aún no cumple todos los requisitos.'
    if (!form.confirmPassword) next.confirmPassword = 'Vuelve a escribir tu contraseña.'
    else if (form.password !== form.confirmPassword) next.confirmPassword = 'Las contraseñas no coinciden.'
    if (!form.mayorEdad) next.mayorEdad = 'Debes confirmar que tienes al menos 18 años.'
    if (!TIPOS.every((tipo) => form.consents[tipo])) next.consents = 'Acepta los tres avisos para crear tu cuenta.'
    setErrors(next)
    enfocar(next)
    return Object.keys(next).length === 0
  }

  async function handleSubmit(e) {
    e.preventDefault()
    if (!validate()) return

    setBusy(true)
    setError('')
    try {
      await api.register({
        email: form.email.trim().toLowerCase(),
        password: form.password,
        mayorEdad: form.mayorEdad,
        consentimientos: TIPOS.map((tipo) => ({ tipo, version: VERSION })),
      })
      navigate('/onboarding', { replace: true })
    } catch (err) {
      let next = {}
      if (err.code === 'EMAIL_TAKEN') next.email = 'Ya existe una cuenta con ese correo.'
      else if (err.code === 'AGE_REQUIREMENT') next.mayorEdad = err.message
      else if (err.code === 'CONSENT_REQUIRED') next.consents = err.message
      else if (err.code === 'VALIDATION_ERROR') next = erroresDeServidor(err.details)

      if (Object.keys(next).length) {
        setErrors(next)
        enfocar(next, true)
      } else if (err.status === 429) {
        setError(err.message || 'Hiciste varios intentos seguidos. Espera un momento e inténtalo de nuevo.')
      } else if (!err.status) {
        setError('No pudimos conectar con el servidor. Revisa tu conexión e inténtalo de nuevo.')
      } else {
        setError(err.message || 'No pudimos crear tu cuenta. Inténtalo de nuevo.')
      }
    } finally {
      setBusy(false)
    }
  }

  const ojo = (
    <button
      type="button"
      className="eye"
      onClick={() => setShowPassword((prev) => !prev)}
      aria-label={showPassword ? 'Ocultar contraseñas' : 'Mostrar contraseñas'}
      aria-pressed={showPassword}
    >
      {showPassword ? <EyeOff size={19} aria-hidden="true" /> : <Eye size={19} aria-hidden="true" />}
    </button>
  )

  return (
    <AuthShell
      title="Crea tu cuenta"
      sub="Toma un minuto. Después completas tu perfil."
      foot={<>¿Ya tienes cuenta? <Link to="/acceso">Inicia sesión</Link></>}
    >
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
        {errors.email && errors.email.startsWith('Ya existe') && (
          <p className="hint" style={{ marginTop: -8 }}><Link className="field-link" to="/acceso">Inicia sesión</Link> o <Link className="field-link" to="/recuperar">recupera tu contraseña</Link>.</p>
        )}

        <Field
          ref={refs.password}
          id="password"
          label="Contraseña"
          type={showPassword ? 'text' : 'password'}
          autoComplete="new-password"
          value={form.password}
          onChange={handleChange('password')}
          error={errors.password}
          disabled={busy}
          hint={(
            <ul className="pw-reglas" aria-label="Requisitos de la contraseña">
              {reglas.map(([texto, ok]) => (
                <li key={texto} className={ok ? 'ok' : ''}>
                  {ok ? <Check size={13} strokeWidth={3} aria-hidden="true" /> : <Circle size={11} aria-hidden="true" />}
                  {texto}<span className="sr-only">{ok ? ' (cumplido)' : ' (pendiente)'}</span>
                </li>
              ))}
            </ul>
          )}
        >
          {ojo}
        </Field>

        <Field
          ref={refs.confirmPassword}
          id="confirmPassword"
          label="Confirma tu contraseña"
          type={showPassword ? 'text' : 'password'}
          autoComplete="new-password"
          value={form.confirmPassword}
          onChange={handleChange('confirmPassword')}
          error={errors.confirmPassword}
          disabled={busy}
          hint={coincide && !errors.confirmPassword ? <span className="pw-coincide"><Check size={13} strokeWidth={3} aria-hidden="true" /> Las contraseñas coinciden</span> : null}
        />

        <fieldset className="auth-grupo">
          <legend>Edad</legend>
          <label className="auth-check" aria-invalid={!!errors.mayorEdad}>
            <input ref={refs.mayorEdad} type="checkbox" checked={form.mayorEdad} onChange={handleChange('mayorEdad')} disabled={busy} aria-describedby={errors.mayorEdad ? 'mayorEdad-e' : undefined} />
            <span>Confirmo que tengo 18 años o más.</span>
          </label>
          {errors.mayorEdad && <small id="mayorEdad-e" className="err" role="alert">{errors.mayorEdad}</small>}
        </fieldset>

        <fieldset className="auth-grupo">
          <legend>Avisos<small>Léelos y acepta los tres para continuar.</small></legend>
          {Object.entries(AVISOS).map(([slug, aviso], n) => (
            <label className="auth-check" key={slug} aria-invalid={!!errors.consents && !form.consents[aviso.tipo]}>
              <input
                ref={n === 0 ? refs.consents : undefined}
                type="checkbox"
                checked={form.consents[aviso.tipo]}
                onChange={() => toggleConsent(aviso.tipo)}
                disabled={busy}
                aria-describedby={errors.consents ? 'consents-e' : undefined}
              />
              <span>
                <b>{aviso.titulo}</b>
                <small>Versión {VERSION} · <Link to={`/avisos/${slug}`} target="_blank" rel="noopener noreferrer">Leer aviso</Link></small>
              </span>
            </label>
          ))}
          {errors.consents && <small id="consents-e" className="err" role="alert">{errors.consents}</small>}
        </fieldset>

        {error && <p className="err box" role="alert"><AlertCircle size={16} aria-hidden="true" /> {error}</p>}

        <button className="btn p full" disabled={busy}>
          {busy && <span className="auth-spin" aria-hidden="true" />}
          {busy ? 'Creando cuenta…' : 'Crear cuenta'}
        </button>
      </form>
    </AuthShell>
  )
}
