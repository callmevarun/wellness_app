import { useState } from 'react' // remembers what is typed
import type { FormEvent } from 'react' // type only, erased at build
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api, refreshCsrf } from '../api/client'
import { Link } from 'react-router' // changes page without reloading
import { APP_NAME, text } from '../strings'

export default function Login() {
  const queryClient = useQueryClient()
  const [email, setEmail] = useState('') // value and its setter
  const [password, setPassword] = useState('')

  const login = useMutation({
    mutationFn: () => api('/api/auth/login/', { method: 'POST', body: { email, password } }),
    onSuccess: async () => {
      await refreshCsrf() // Django issues a new token at login
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' }) // nothing from a previous user
      await queryClient.resetQueries({ queryKey: ['me'] }) // ask again; the Gate then redirects
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault() // stop the browser reloading the page
    login.mutate() // send the request
  }

  return (
    <main className="page stack">
      <h1>{APP_NAME}</h1>
      <form className="card stack" onSubmit={submit}> {/* a form lets the Enter key submit */}
        <label className="field">
          {text.email}
          <input className="input" type="email" autoComplete="username" required
            value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="field">
          {text.password}
          <input className="input" type="password" autoComplete="current-password" required
            value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {login.isError && <p className="error" role="alert">{login.error.message}</p>}
        <button className="btn btn-primary" disabled={login.isPending}>{text.logIn}</button> {/* blocks double taps */}
      </form>
      <Link to="/forgot-password">{text.goForgot}</Link>
      <Link to="/register">{text.goRegister}</Link>
    </main>
  )
}