
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Eye, EyeOff } from 'lucide-react'
import AuthShell from '../../components/AuthShell.jsx'
import Field from '../../components/Field.jsx'
import { api } from '../../lib/api.js'
import { AVISOS, VERSION } from '../../data/avisos.js'

const TIPOS = Object.values(AVISOS).map((aviso) => aviso.tipo)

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
  const [showConfirmPassword, setShowConfirmPassword] = useState(false)
  const [errors, setErrors] = useState({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const handleChange = (key) => (e) => {
    const value = e.target.type === 'checkbox'
      ? e.target.checked
      : e.target.value

    setForm((prev) => ({ ...prev, [key]: value }))
    setErrors((prev) => ({ ...prev, [key]: '' }))
    setError('')
  }

  const toggleConsent = (tipo) => {
    setForm((prev) => ({
      ...prev,
      consents: {
        ...prev.consents,
        [tipo]: !prev.consents[tipo],
      },
    }))
    setErrors((prev) => ({ ...prev, consents: '' }))
  }

  function validate() {
    const next = {}

    if (!form.email.trim()) {
      next.email = 'Escribe tu correo electrónico.'
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
      next.email = 'Escribe un correo electrónico válido.'
    }

    if (!form.password) {
      next.password = 'Escribe una contraseña.'
    } else if (form.password.length < 8) {
      next.password = 'La contraseña debe tener al menos 8 caracteres.'
    }

    if (form.password !== form.confirmPassword) {
      next.confirmPassword = 'Las contraseñas no coinciden.'
    }

    if (!form.mayorEdad) {
      next.mayorEdad = 'Debes confirmar que tienes al menos 18 años.'
    }

    if (!TIPOS.every((tipo) => form.consents[tipo])) {
      next.consents = 'Debes aceptar los tres avisos para crear tu cuenta.'
    }

    setErrors(next)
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
        consentimientos: TIPOS.map((tipo) => ({
          tipo,
          version: VERSION,
        })),
      })

      navigate('/onboarding')
    } catch (err) {
      const message = err.message || ''

      if (err.status === 409 || /correo|email/i.test(message)) {
        setError('Ese correo ya está registrado.')
      } else if (err.status === 422) {
        setError(message || 'No se pudo validar el registro. Revisa tus datos y consentimientos.')
      } else if (err.status === 400) {
        setError(message || 'Revisa los datos ingresados.')
      } else {
        setError('No pudimos crear tu cuenta. Inténtalo de nuevo.')
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell
      title="Crea tu cuenta"
      sub="Empieza a llevar un registro de tu alimentación."
      foot={<>¿Ya tienes cuenta? <Link to="/login">Inicia sesión</Link></>}
    >
      <form onSubmit={handleSubmit} noValidate>
        <Field
          id="email"
          label="Correo electrónico"
          type="email"
          autoComplete="email"
          value={form.email}
          onChange={handleChange('email')}
          error={errors.email}
          disabled={busy}
        />

        <Field
          id="password"
          label="Contraseña"
          type={showPassword ? 'text' : 'password'}
          autoComplete="new-password"
          value={form.password}
          onChange={handleChange('password')}
          error={errors.password}
          disabled={busy}
        >
          <button
            type="button"
            className="eye"
            onClick={() => setShowPassword((prev) => !prev)}
            aria-label={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
          >
            {showPassword ? <EyeOff size={20} /> : <Eye size={20} />}
          </button>
        </Field>

        <Field
          id="confirmPassword"
          label="Confirmar contraseña"
          type={showConfirmPassword ? 'text' : 'password'}
          autoComplete="new-password"
          value={form.confirmPassword}
          onChange={handleChange('confirmPassword')}
          error={errors.confirmPassword}
          disabled={busy}
        >
          <button
            type="button"
            className="eye"
            onClick={() => setShowConfirmPassword((prev) => !prev)}
            aria-label={showConfirmPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
          >
            {showConfirmPassword ? <EyeOff size={20} /> : <Eye size={20} />}
          </button>
        </Field>

        <fieldset className="onb-step">
          <legend>Verificación de edad</legend>
          <label className="opt">
            <input
              type="checkbox"
              checked={form.mayorEdad}
              onChange={handleChange('mayorEdad')}
              disabled={busy}
            />
            <span>Confirmo que tengo al menos 18 años.</span>
          </label>
          {errors.mayorEdad && <small className="err" role="alert">{errors.mayorEdad}</small>}
        </fieldset>

        <fieldset className="onb-step">
          <legend>Avisos y consentimientos</legend>
          <p className="sub">
            Lee los siguientes avisos. Para crear tu cuenta debes aceptar los tres.
          </p>

          {Object.entries(AVISOS).map(([slug, aviso]) => (
            <label className="opt" key={slug}>
              <input
                type="checkbox"
                checked={form.consents[aviso.tipo]}
                onChange={() => toggleConsent(aviso.tipo)}
                disabled={busy}
              />
              <span>
                <b>{aviso.titulo}</b>
                <small>
                  Versión {VERSION}.{' '}
                  <Link to={`/avisos/${slug}`} target="_blank" rel="noopener noreferrer">
                    Leer aviso
                  </Link>
                </small>
              </span>
            </label>
          ))}

          {errors.consents && <small className="err" role="alert">{errors.consents}</small>}
        </fieldset>

        {error && <p className="err box" role="alert">{error}</p>}

        <button className="btn p full" disabled={busy}>
          {busy ? 'Creando cuenta…' : 'Crear cuenta'}
        </button>
      </form>
    </AuthShell>
  )
}
