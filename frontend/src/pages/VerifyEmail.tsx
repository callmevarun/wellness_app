import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router' // useSearchParams reads the ?token=... part
import { api } from '../api/client'
import { text } from '../strings'

export default function VerifyEmail() {
  const [params] = useSearchParams()
  const token = params.get('token') // null if the link has none
  const queryClient = useQueryClient()

  const verify = useMutation({
    mutationFn: () => api('/api/auth/verify-email/', { method: 'POST', body: { token } }),
    onSuccess: () => queryClient.resetQueries({ queryKey: ['me'] }), // a logged-in user's state changed
  })

  return (
    <main className="page stack">
      <h1>{text.verifyTitle}</h1>
      {verify.isSuccess ? (
        <p role="status">{text.verified}</p>
      ) : (
        <button className="btn btn-primary" disabled={!token || verify.isPending} onClick={() => verify.mutate()}>
          {text.verifyButton}
        </button>
      )}
      {!token && <p className="error">{text.badLink}</p>}
      {verify.isError && <p className="error" role="alert">{verify.error.message}</p>}
      <Link to="/">{text.continue}</Link> {/* the Gate picks the right screen */}
    </main>
  )
}