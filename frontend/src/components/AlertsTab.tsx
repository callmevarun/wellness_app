import { useQuery } from '@tanstack/react-query'
import { NavLink } from 'react-router'
import { api } from '../api/client'
import { text } from '../strings'

interface Props { // optional settings, so the old tab bars keep working without any change
  className?: string // how the link looks; the old tab bars rely on the default 'tab'
  onNavigate?: () => void // runs after a click, so the phone menu can close itself
}

export default function AlertsTab({ className = 'tab', onNavigate }: Props) { // the "Alerts" link with an unread count, shared by every navigation
  const unread = useQuery({
    queryKey: ['unread-count'],
    queryFn: () => api<{ unread: number }>('/api/notifications/unread-count/'),
    refetchInterval: 60_000, // ask again every minute, so a new alert appears without a refresh
  })
  const count = unread.data?.unread ?? 0
  return (
    <NavLink className={className} to="/notifications" onClick={onNavigate}> {/* NavLink adds aria-current="page" on this page */}
      {text.navAlerts}
      {count > 0 && <span className="badge"> {count > 99 ? '99+' : count}</span>} {/* a number, not only a colour */}
    </NavLink>
  )
}