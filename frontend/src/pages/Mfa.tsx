import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api, refreshCsrf } from '../api/client'
import LogoutButton from '../components/LogoutButton.tsx'
import { text } from '../strings'

export default function Mfa() {
  const queryClient = useQueryClient()
  const [code, setCode] = useState('')

  const verify = useMutation({
    mutationFn: () => api('/api/auth/mfa/verify/', { method: 'POST', body: { code: code.trim() } }), // trim pasted spaces
    onSuccess: async () => {
      await refreshCsrf() // safe even if the token did not change
      await queryClient.resetQueries({ queryKey: ['me'] }) // now OK, so the Gate moves on
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    verify.mutate()
  }

  return (
    <main className="page stack">
      <h1>{text.mfaTitle}</h1>
      <form className="card stack" onSubmit={submit}>
        <label className="field">
          {text.mfaLabel} {/* not numeric-only: recovery codes have letters */}
          <input className="input" autoComplete="one-time-code" autoCapitalize="none" maxLength={32} required
            value={code} onChange={(e) => setCode(e.target.value)} />
        </label>
        {verify.isError && <p className="error" role="alert">{verify.error.message}</p>}
        <button className="btn btn-primary" disabled={verify.isPending}>{text.verify}</button>
      </form>
      <LogoutButton />
    </main>
  )
}