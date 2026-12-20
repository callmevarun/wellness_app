import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router' // reads ?uid=...&token=...
import PasswordField from '../components/PasswordField.tsx'
import { api } from '../api/client'
import { fieldErrors } from '../api/errors'
import { FormErrors } from '../components/Field.tsx'
import SubmitButton from '../components/SubmitButton.tsx'
import { text } from '../strings'

export default function ResetPassword() {
  const [params] = useSearchParams()
  const uid = params.get('uid') // which account
  const token = params.get('token') // proof the link is genuine
  const [password, setPassword] = useState('')
  const queryClient = useQueryClient()

  const reset = useMutation({
    mutationFn: () => api('/api/auth/password-reset/confirm/', { method: 'POST', body: { uid, token, password } }),
    onSuccess: () => queryClient.resetQueries({ queryKey: ['me'] }), // a changed password ends old sessions
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    if (reset.isPending) return // a second Enter while saving does nothing
    reset.mutate()
  }
  const errors = fieldErrors(reset.error)

  return (
    <main className="page stack">
      <h1>{text.resetTitle}</h1>
      {!uid || !token ? ( // half a link: don't show a form that can't work
        <p className="error">{text.badLink}</p>
      ) : reset.isSuccess ? (
        <p role="status">{text.passwordChanged}</p>
      ) : (
        <form className="card stack" onSubmit={submit}>
          <PasswordField label={text.newPassword} autoComplete="new-password" value={password} onChange={setPassword} errors={errors.password} />
          <FormErrors error={reset.error} shown={['password']} /> {/* an expired link, rate limit, offline... */}
          <SubmitButton pending={reset.isPending}>{text.savePassword}</SubmitButton>
        </form>
      )}
      <Link to="/forgot-password">{text.newLink}</Link> {/* way out if the link expired */}
      <Link to="/">{text.continue}</Link>
    </main>
  )
}