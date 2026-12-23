import { useState } from 'react' // remembers what is typed
import type { FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query' // for actions that change data
import { Link } from 'react-router' // changes page without reloading
import GoogleButton from '../components/GoogleButton.tsx' // sign in with Google
import PasswordField from '../components/PasswordField.tsx'
import { api } from '../api/client'
import { fieldErrors } from '../api/errors'
import Field, { FormErrors } from '../components/Field.tsx'
import SubmitButton from '../components/SubmitButton.tsx'
import { text } from '../strings'

export default function Register() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const register = useMutation({
    mutationFn: () => api('/api/auth/register/', { method: 'POST', body: { email, password } }),
  })

  function submit(event: FormEvent) {
    event.preventDefault() // no page reload
    if (register.isPending) return // a second Enter while sending does nothing
    register.mutate()
  }
  const errors = fieldErrors(register.error) // what the server said about each box

  if (register.isSuccess) { // same words whether or not the email already existed
    return (
      <main className="page stack">
        <h1>{text.checkEmailTitle}</h1>
        <p>{text.checkEmail}</p>
        <Link to="/login">{text.goLogin}</Link>
      </main>
    )
  }

  return (
    <main className="page stack">
      <h1>{text.registerTitle}</h1>
      <form className="card stack" onSubmit={submit}>
        <Field label={text.email} errors={errors.email}>
          <input className="input" type="email" autoComplete="username" required
            value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <PasswordField label={text.password} autoComplete="new-password" value={password} onChange={setPassword} errors={errors.password} />
        <FormErrors error={register.error} shown={['email', 'password']} /> {/* rate limit, offline... */}
        <SubmitButton pending={register.isPending} pendingLabel={text.creatingAccount}>{text.register}</SubmitButton>
      </form>
      <GoogleButton /> {/* draws its own divider; nothing if not configured */}
      <Link to="/login">{text.goLogin}</Link>
    </main>
  )
}