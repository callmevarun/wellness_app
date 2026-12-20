import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { useMe } from '../auth/session'
import { FormErrors } from '../components/Field.tsx'
import Icon from '../components/Icon.tsx'
import NotificationCard from '../components/NotificationCard.tsx'
import type { Notice } from '../components/notificationInfo.ts'
import { useToast } from '../hooks/useToast'
import { text } from '../strings'

const SERVER_LIMIT = 50 // the server sends the newest 50

export default function Notifications() {
  const queryClient = useQueryClient()
  const toast = useToast()
  const me = useMe()
  const list = useQuery({ queryKey: ['notifications'], queryFn: () => api<Notice[]>('/api/notifications/') })

  const refresh = () => Promise.all([
    queryClient.invalidateQueries({ queryKey: ['notifications'] }),
    queryClient.invalidateQueries({ queryKey: ['unread-count'] }), // the numbers on the sidebar and the phone's bell
  ])
  const markOne = useMutation({
    mutationFn: (id: string) => api(`/api/notifications/${id}/read/`, { method: 'POST' }),
    onSuccess: refresh,
  })
  const markAll = useMutation({
    mutationFn: () => api('/api/notifications/read-all/', { method: 'POST' }),
    onSuccess: async () => { await refresh(); toast(text.toastAllRead) },
  })

  const rows = list.data ?? []
  const fresh = rows.filter((n) => !n.is_read) // "New": still waiting for her
  const earlier = rows.filter((n) => n.is_read)
  const card = (n: Notice) => (
    <NotificationCard key={n.id} notice={n} role={me.data?.role} busy={markOne.isPending} onRead={(id) => markOne.mutate(id)} />
  )

  return (
    <div className="stack"> {/* the shell around this page already provides <main> */}
      <h1>{text.alertsTitle}</h1>
      {rows.length > 0 && (
        <div className="row row-between">
          <p className="muted" aria-live="polite">{fresh.length > 0 ? `${fresh.length} ${text.unreadWord}` : text.noUnread}</p>
          {fresh.length > 0 && (
            <button className="btn btn-secondary" disabled={markAll.isPending} onClick={() => markAll.mutate()}>{text.markAllRead}</button>
          )}
        </div>
      )}
      <FormErrors error={markAll.error ?? markOne.error} shown={[]} />
      {list.isPending && <p className="muted">{text.loading}</p>}
      {list.isError && <p className="error" role="alert">{list.error.message}</p>}
      {list.data?.length === 0 && (
        <div className="empty card"> {/* the page is never just blank */}
          <Icon name="circle-check" size={28} />
          <strong>{text.caughtUp}</strong>
          <p className="muted">{text.caughtUpHint}</p>
        </div>
      )}
      {fresh.length > 0 && (
        <section className="stack" aria-labelledby="alerts-new">
          <h2 id="alerts-new">{text.alertsNew}</h2>
          <ul className="stack plain-list">{fresh.map(card)}</ul>
        </section>
      )}
      {earlier.length > 0 && (
        <section className="stack" aria-labelledby="alerts-earlier">
          <h2 id="alerts-earlier">{text.alertsEarlier}</h2>
          <ul className="stack plain-list">{earlier.map(card)}</ul>
        </section>
      )}
      {rows.length >= SERVER_LIMIT && <p className="muted">{text.alertsCap}</p>} {/* so a long list does not look complete when it is not */}
    </div>
  )
}