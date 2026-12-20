import { useState } from 'react' // remembers whether the password is visible
import { text } from '../strings'
import Field from './Field.tsx'

interface Props { // what the parent screen must pass in
  label: string
  value: string
  onChange: (value: string) => void // hands the typed text back up
  autoComplete: 'current-password' | 'new-password'
  errors?: string[] // what the server said is wrong with the password, shown right under the box
}

export default function PasswordField({ label, value, onChange, autoComplete, errors }: Props) {
  const [show, setShow] = useState(false)
  return (
    <>
      <Field label={label} errors={errors}>
        <input className="input" type={show ? 'text' : 'password'} autoComplete={autoComplete} required
          value={value} onChange={(e) => onChange(e.target.value)} />
      </Field>
      <label className="check"> {/* tapping the words also ticks the box */}
        <input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} />
        {text.showPassword}
      </label>
    </>
  )
}