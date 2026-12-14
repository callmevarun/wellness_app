import { useMutation, useQueryClient } from '@tanstack/react-query' // a write action, and the cache
import { api } from '../api/client'
import { text } from '../strings'

export default function LogoutButton() {
  const queryClient = useQueryClient()
  const logout = useMutation({
    mutationFn: () => api('/api/auth/logout/', { method: 'POST' }), // ends the session in Django
    onSuccess: () => {
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' }) // drop this person's data
      queryClient.setQueryData(['me'], null) // "nobody", so the Gate moves to /login
    },
  })

  return (
    <div className="stack">
      <button className="btn btn-secondary" disabled={logout.isPending} onClick={() => logout.mutate()}>
        {text.logOut}
      </button>
      {logout.isError && <p className="error" role="alert">{logout.error.message}</p>}
    </div>
  )
}