import { useState } from 'react' // remembers whether the password is visible
import { text } from '../strings'

interface Props { // what the parent screen must pass in
  label: string
  value: string
  onChange: (value: string) => void // hands the typed text back up
  autoComplete: 'current-password' | 'new-password'
}

export default function PasswordField({ label, value, onChange, autoComplete }: Props) {
  const [show, setShow] = useState(false)
  return (
    <>
      <label className="field">
        {label}
        <input className="input" type={show ? 'text' : 'password'} autoComplete={autoComplete} required
          value={value} onChange={(e) => onChange(e.target.value)} />
      </label>
      <label className="check"> {/* tapping the words also ticks the box */}
        <input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} />
        {text.showPassword}
      </label>
    </>
  )
}