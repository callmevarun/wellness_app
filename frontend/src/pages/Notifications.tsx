import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import CustomerNav from '../components/CustomerNav.tsx'
import StaffNav from '../components/StaffNav.tsx'
import { useMe } from '../auth/session'
import { text } from '../strings'

interface Notice {
  id: string
  title: string
  message: string
  is_read: boolean
  created_at: string
}

export default function Notifications() {
  const me = useMe()
  const queryClient = useQueryClient()
  const list = useQuery({ queryKey: ['notifications'], queryFn: () => api<Notice[]>('/api/notifications/') })

  const refresh = () => Promise.all([
    queryClient.invalidateQueries({ queryKey: ['notifications'] }),
    queryClient.invalidateQueries({ queryKey: ['unread-count'] }), // the number on the tab
  ])
  const markOne = useMutation({
    mutationFn: (id: string) => api(`/api/notifications/${id}/read/`, { method: 'POST' }),
    onSuccess: refresh,
  })
  const markAll = useMutation({
    mutationFn: () => api('/api/notifications/read-all/', { method: 'POST' }),
    onSuccess: refresh,
  })
  const anyUnread = (list.data ?? []).some((n) => !n.is_read)

  return (
    <main className="page stack">
      {me.data?.role === 'STAFF' ? <StaffNav /> : <CustomerNav />}
      <h1>{text.alertsTitle}</h1>
      {anyUnread && (
        <button className="btn btn-secondary" disabled={markAll.isPending} onClick={() => markAll.mutate()}>{text.markAllRead}</button>
      )}
      {list.isPending && <p className="muted">{text.loading}</p>}
      {list.isError && <p className="error" role="alert">{list.error.message}</p>}
      {list.data?.length === 0 && <p className="muted">{text.noAlerts}</p>}
      <ul className="stack plain-list">
        {list.data?.map((n) => (
          <li key={n.id} className={n.is_read ? 'card stack muted' : 'card stack'}>
            <div><strong>{n.title}</strong>{!n.is_read && <span className="badge"> {text.newWord}</span>}</div>
            <div>{n.message}</div>
            <div className="muted">{new Date(n.created_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}</div>
            {!n.is_read && (
              <button className="btn btn-secondary" disabled={markOne.isPending} onClick={() => markOne.mutate(n.id)}>{text.markRead}</button>
            )}
          </li>
        ))}
      </ul>
    </main>
  )
}