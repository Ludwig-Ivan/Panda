import { forwardRef } from 'react'

const Field = forwardRef(function Field({ label, error, hint, id, children, ...props }, ref) {
  const describedBy = [error && `${id}-e`, hint && `${id}-h`].filter(Boolean).join(' ') || undefined
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="field-row">
        <input ref={ref} id={id} aria-invalid={!!error} aria-describedby={describedBy} {...props} />
        {children}
      </div>
      {hint && <div id={`${id}-h`} className="field-hint">{hint}</div>}
      {error && <small id={`${id}-e`} className="err" role="alert">{error}</small>}
    </div>
  )
})

export default Field
