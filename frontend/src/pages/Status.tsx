import { useMutation } from '@tanstack/react-query'
import { api } from '../api/client'
import { useMe } from '../auth/session'
import LogoutButton from '../components/LogoutButton.tsx'
import PendingDetails from '../components/PendingDetails.tsx'
import { text } from '../strings'

export default function Status() {
  const me = useMe()
  const resend = useMutation({ // only used for an unverified email
    mutationFn: () => api('/api/auth/resend-verification/', { method: 'POST', body: { email: me.data?.email } }),
  })
  const state = me.data?.access_state ?? '' // ?. and ?? cover "no data"

  return (
    <main className="page stack">
      <h1>{text.statusTitle}</h1>
      {state === 'PENDING' ? (
        <PendingDetails /> // the form, or "waiting" once it is filled in
      ) : (
        <p>{text.status[state] ?? text.genericError}</p>
      )}
      {state === 'EMAIL_UNVERIFIED' && (
        <button className="btn btn-primary" disabled={resend.isPending} onClick={() => resend.mutate()}>
          {text.resend}
        </button>
      )}
      {resend.isSuccess && <p role="status">{text.resent}</p>}
      {resend.isError && <p className="error" role="alert">{resend.error.message}</p>}
      <button className="btn btn-secondary" onClick={() => void me.refetch()}>{text.checkAgain}</button>
      <LogoutButton />
    </main>
  )
}