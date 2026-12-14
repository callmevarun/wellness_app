import { useState } from 'react' // remembers the typed email
import type { FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Link } from 'react-router'
import { api } from '../api/client'
import { text } from '../strings'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const request = useMutation({ // asks Django to email a reset link
    mutationFn: () => api('/api/auth/password-reset/', { method: 'POST', body: { email } }),
  })

  function submit(event: FormEvent) {
    event.preventDefault() // no page reload
    request.mutate()
  }

  return (
    <main className="page stack">
      <h1>{text.forgotTitle}</h1>
      {request.isSuccess ? ( // the same message whether or not the account exists
        <p role="status">{text.resetSent}</p>
      ) : (
        <form className="card stack" onSubmit={submit}>
          <label className="field">
            {text.email}
            <input className="input" type="email" autoComplete="username" required
              value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          {request.isError && <p className="error" role="alert">{request.error.message}</p>}
          <button className="btn btn-primary" disabled={request.isPending}>{text.sendLink}</button>
        </form>
      )}
      <Link to="/login">{text.goLogin}</Link>
    </main>
  )
}