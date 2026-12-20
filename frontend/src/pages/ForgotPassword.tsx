import { useState } from 'react' // remembers the typed email
import type { FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api } from '../api/client'
import Field, { FormErrors } from '../components/Field.tsx'
import SubmitButton from '../components/SubmitButton.tsx'
import { text } from '../strings'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const request = useMutation({ // asks Django to email a reset link
    mutationFn: () => api('/api/auth/password-reset/', { method: 'POST', body: { email } }),
  })

  function submit(event: FormEvent) {
    event.preventDefault() // no page reload
    if (request.isPending) return // a second Enter while sending does nothing
    request.mutate()
  }

  return (
    <main className="page stack">
      <h1>{text.forgotTitle}</h1>
      {request.isSuccess ? ( // the same message whether or not the account exists
        <p role="status">{text.resetSent}</p>
      ) : (
        <form className="card stack" onSubmit={submit}>
          <Field label={text.email}>
            <input className="input" type="email" autoComplete="username" required
              value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          <FormErrors error={request.error} shown={[]} />
          <SubmitButton pending={request.isPending} pendingLabel={text.sendingLink}>{text.sendLink}</SubmitButton>
        </form>
      )}
      <Link to="/login">{text.goLogin}</Link>
    </main>
  )
}