import { useQuery } from '@tanstack/react-query'
import { NavLink } from 'react-router'
import { api } from '../api/client'
import { text } from '../strings'

export default function AlertsTab() { // the "Alerts" tab with an unread count, shared by both navigation bars
  const unread = useQuery({
    queryKey: ['unread-count'],
    queryFn: () => api<{ unread: number }>('/api/notifications/unread-count/'),
    refetchInterval: 60_000, // ask again every minute, so a new alert appears without a refresh
  })
  const count = unread.data?.unread ?? 0
  return (
    <NavLink className="tab" to="/notifications">
      {text.navAlerts}
      {count > 0 && <span className="badge"> {count > 99 ? '99+' : count}</span>} {/* a number, not only a colour */}
    </NavLink>
  )
}