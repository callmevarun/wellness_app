import { useState } from 'react' // remembers what is typed
import type { FormEvent } from 'react' // type only, erased at build
import { useMutation, useQueryClient } from '@tanstack/react-query'
import Field, { FormErrors } from '../components/Field.tsx'
import GoogleButton from '../components/GoogleButton.tsx' // sign in with Google
import PasswordField from '../components/PasswordField.tsx'
import SubmitButton from '../components/SubmitButton.tsx'
import { api, refreshCsrf } from '../api/client'
import { Link } from 'react-router' // changes page without reloading
import { APP_NAME, text } from '../strings'
import Logo from '../components/Logo.tsx' // the sprout mark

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
    if (login.isPending) return // a second Enter while logging in does nothing
    login.mutate() // send the request
  }

  return (
    <main className="page stack">
      <Logo size={72} /> {/* large mark above the heading */}
      <h1>{text.welcome}<br />{APP_NAME}</h1> {/* <br /> starts a new line */}
      <form className="card stack" onSubmit={submit}> {/* a form lets the Enter key submit */}
        <Field label={text.email}>
          <input className="input" type="email" autoComplete="username" required
            value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <PasswordField label={text.password} autoComplete="current-password" value={password} onChange={setPassword} />
        <FormErrors error={login.error} shown={[]} /> {/* wrong password, too many attempts, offline... */}
        <SubmitButton pending={login.isPending} pendingLabel={text.loggingIn}>{text.logIn}</SubmitButton> {/* blocks double taps */}
      </form>
      <GoogleButton /> {/* draws its own divider; nothing if not configured */}
      <div className="links"> {/* one link per line */}
        <Link to="/register">{text.goRegister}</Link>
        <Link to="/forgot-password">{text.goForgot}</Link>
      </div>
    </main>
  )
}