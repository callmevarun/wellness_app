import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router' // reads ?uid=...&token=...
import { api, ApiError } from '../api/client'
import { text } from '../strings'

function errorsFrom(error: Error): string[] { // weak password arrives as {"password": [...]}
  if (error instanceof ApiError && error.status === 400) {
    const data = error.data as { password?: string[] } // ? means it may be missing
    if (data.password) return data.password
  }
  return [error.message] // expired link, rate limit, offline
}

export default function ResetPassword() {
  const [params] = useSearchParams()
  const uid = params.get('uid') // which account
  const token = params.get('token') // proof the link is genuine
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const queryClient = useQueryClient()

  const reset = useMutation({
    mutationFn: () => api('/api/auth/password-reset/confirm/', { method: 'POST', body: { uid, token, password } }),
    onSuccess: () => queryClient.resetQueries({ queryKey: ['me'] }), // a changed password ends old sessions
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    reset.mutate()
  }

  return (
    <main className="page stack">
      <h1>{text.resetTitle}</h1>
      {!uid || !token ? ( // half a link: don't show a form that can't work
        <p className="error">{text.badLink}</p>
      ) : reset.isSuccess ? (
        <p role="status">{text.passwordChanged}</p>
      ) : (
        <form className="card stack" onSubmit={submit}>
          <label className="field">
            {text.newPassword}
            <input className="input" type={show ? 'text' : 'password'} autoComplete="new-password" required
              value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          <label className="row">
            <input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} />
            {text.showPassword}
          </label>
          {reset.isError && (
            <div className="error" role="alert">
              {errorsFrom(reset.error).map((message) => <p key={message}>{message}</p>)}
            </div>
          )}
          <button className="btn btn-primary" disabled={reset.isPending}>{text.savePassword}</button>
        </form>
      )}
      <Link to="/forgot-password">{text.newLink}</Link> {/* way out if the link expired */}
      <Link to="/">{text.continue}</Link>
    </main>
  )
}