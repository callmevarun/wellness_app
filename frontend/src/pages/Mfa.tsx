import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api, refreshCsrf } from '../api/client'
import { fieldErrors } from '../api/errors'
import Field, { FormErrors } from '../components/Field.tsx'
import LogoutButton from '../components/LogoutButton.tsx'
import SubmitButton from '../components/SubmitButton.tsx'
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
    if (verify.isPending) return // a second Enter while checking does nothing
    verify.mutate()
  }
  const errors = fieldErrors(verify.error)

  return (
    <main className="page stack">
      <h1>{text.mfaTitle}</h1>
      <form className="card stack" onSubmit={submit}>
        {/* not numeric-only: recovery codes have letters */}
        <Field label={text.mfaLabel} errors={errors.code}>
          <input className="input" autoComplete="one-time-code" autoCapitalize="none" maxLength={32} required
            value={code} onChange={(e) => setCode(e.target.value)} />
        </Field>
        <FormErrors error={verify.error} shown={['code']} />
        <SubmitButton pending={verify.isPending} pendingLabel={text.checkingCode}>{text.verify}</SubmitButton>
      </form>
      <LogoutButton />
    </main>
  )
}