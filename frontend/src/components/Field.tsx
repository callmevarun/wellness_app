import { cloneElement, useId } from 'react'
import type { HTMLAttributes, ReactElement } from 'react'
import { messagesFrom } from '../api/errors'

interface FieldProps {
  label: string // the words above the box (put "(optional)" in the label itself when a field is optional)
  hint?: string // a short help line below the box
  errors?: string[] // what the server said is wrong with THIS field
  children: ReactElement<HTMLAttributes<HTMLElement>> // the <input>, <select>... itself
}

// One form field: label, the box, a hint, and its own error message right under it.
export default function Field({ label, hint, errors = [], children }: FieldProps) {
  const id = useId() // a unique id, so the box can point at its hint and its error
  const invalid = errors.length > 0
  const describedBy = [hint ? `${id}-hint` : '', invalid ? `${id}-error` : ''].filter(Boolean).join(' ') || undefined
  // cloneElement hands the box two extra attributes: "this is invalid" and "read the hint and error when focused"
  const box = cloneElement(children, { 'aria-invalid': invalid || undefined, 'aria-describedby': describedBy })
  return (
    <div className="field-group">
      <label className="field">
        {label}
        {box}
      </label>
      {hint && <p id={`${id}-hint`} className="muted">{hint}</p>}
      {invalid && <div id={`${id}-error`} className="error" role="alert">{errors.map((m) => <p key={m}>{m}</p>)}</div>}
    </div>
  )
}

// The errors that do NOT belong to a field on this form (a refused action, offline, a rate limit...).
// "shown" lists the fields that display their own error, so they are not repeated here.
export function FormErrors({ error, shown }: { error: Error | null; shown: string[] }) {
  if (!error) return null
  const lines = messagesFrom(error, shown)
  if (lines.length === 0) return null
  return <div className="error" role="alert">{lines.map((m) => <p key={m}>{m}</p>)}</div>
}