import { NavLink } from 'react-router'
import { useUnreadCount } from '../api/notificationQueries'
import { text } from '../strings'
import Icon from './Icon.tsx'
import type { IconName } from './Icon.tsx'

interface Props { // optional settings, so the old tab bars keep working without any change
  className?: string // how the link looks; the old tab bars rely on the default 'tab'
  onNavigate?: () => void // runs after a click, so the phone menu can close itself
  icon?: IconName // a picture before the word; the old tab bars leave it out
}

export default function AlertsTab({ className = 'tab', onNavigate, icon }: Props) { // the "Alerts" link with an unread count, shared by every navigation
  const unread = useUnreadCount() // shared with the phone's top-bar bell
  const count = unread.data?.unread ?? 0
  return (
    <NavLink className={className} to="/notifications" onClick={onNavigate}> {/* NavLink adds aria-current="page" on this page */}
      {icon ? <span className="nav-label"><Icon name={icon} />{text.navAlerts}</span> : text.navAlerts}
      {count > 0 && <span className="badge"> {count > 99 ? '99+' : count}</span>} {/* a number, not only a colour */}
    </NavLink>
  )
}