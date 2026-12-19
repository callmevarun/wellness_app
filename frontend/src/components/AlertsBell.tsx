import { NavLink } from 'react-router'
import { useMe } from '../auth/session'
import { useUnreadCount } from '../api/notificationQueries'
import { text } from '../strings'
import Icon from './Icon.tsx'

// The alerts link for the phone's top bar, so an unread alert is visible without opening the menu.
export default function AlertsBell() {
  const me = useMe()
  const unread = useUnreadCount()
  const count = unread.data?.unread ?? 0
  if (me.data?.role === 'TECH_ADMIN') return null // the technical admin has no alerts screen
  return (
    <NavLink
      className="shell-bell"
      to="/notifications"
      aria-label={count > 0 ? `${text.navAlerts}, ${count} ${text.newWord.toLowerCase()}` : text.navAlerts} // the icon has no words, so the label says everything
    >
      <Icon name="bell" size={22} />
      {count > 0 && <span className="shell-bell-badge" aria-hidden="true">{count > 99 ? '99+' : count}</span>} {/* the label above already says the number */}
    </NavLink>
  )
}