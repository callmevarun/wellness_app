import { useState } from 'react' // remembers what is typed
import type { FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query' // for actions that change data
import { Link } from 'react-router' // changes page without reloading
import { api, ApiError } from '../api/client'
import { text } from '../strings'

// Django sends field errors as {"password": ["Too short.", ...]}, not as "detail"
function errorsFrom(error: Error): string[] {
  if (error instanceof ApiError && error.status === 400) {
    const data = error.data as Record<string, string[]> // tell TypeScript the shape
    const list = [...(data.email ?? []), ...(data.password ?? [])] // join both, either may be missing
    if (list.length > 0) return list
  }
  return [error.message] // rate limit, offline and so on
}

export default function Register() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false) // is the password visible?

  const register = useMutation({
    mutationFn: () => api('/api/auth/register/', { method: 'POST', body: { email, password } }),
  })

  function submit(event: FormEvent) {
    event.preventDefault() // no page reload
    register.mutate()
  }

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
        <label className="field">
          {text.email}
          <input className="input" type="email" autoComplete="username" required
            value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="field">
          {text.password}
          {/* "new-password" lets the phone suggest a strong one */}
          <input className="input" type={show ? 'text' : 'password'} autoComplete="new-password" required
            value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <label className="row">
          <input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} />
          {text.showPassword}
        </label>
        {register.isError && (
          <div className="error" role="alert">
            {errorsFrom(register.error).map((message) => <p key={message}>{message}</p>)} {/* one line each */}
          </div>
        )}
        <button className="btn btn-primary" disabled={register.isPending}>{text.register}</button>
      </form>
      <Link to="/login">{text.goLogin}</Link>
    </main>
  )
}