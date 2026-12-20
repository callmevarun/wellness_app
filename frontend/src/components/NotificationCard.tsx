import { Link } from 'react-router'
import { text } from '../strings'
import Icon from './Icon.tsx'
import { describeNotice, formatWhen } from './notificationInfo.ts'
import type { Notice } from './notificationInfo.ts'

interface Props {
  notice: Notice
  role: string | undefined
  busy: boolean // true while a "mark read" request is running
  onRead: (id: string) => void // marks one alert as read
}

// One alert. Important ones (somebody has to act) get a warm edge and a warm icon; routine ones stay plain.
export default function NotificationCard({ notice: n, role, busy, onRead }: Props) {
  const view = describeNotice(n, role)
  const classes = ['card', 'alert-card']
  if (view.important) classes.push('alert-card-important')
  if (n.is_read) classes.push('alert-card-read')

  return (
    <li className={classes.join(' ')}>
      <span className={view.important ? 'alert-icon alert-icon-warn' : 'alert-icon'}><Icon name={view.icon} size={20} /></span>
      <div className="alert-body stack">
        <div className="row row-between">
          <span className={view.important ? 'chip chip-warn' : 'chip chip-neutral'}>{view.label}</span>
          {!n.is_read && <span className="alert-new"><span className="alert-dot" aria-hidden="true" />{text.newWord}</span>} {/* a dot AND the word */}
        </div>
        <div className="alert-title">{n.title}</div>
        <div>{n.message}</div>
        <div className="muted">{formatWhen(n.created_at)}</div>
        {(view.href || !n.is_read) && (
          <div className="row">
            {view.href && view.openLabel && (
              // opening an unread alert also marks it read, in the same tap
              <Link className={view.important && !n.is_read ? 'btn btn-primary' : 'btn btn-secondary'} to={view.href}
                onClick={() => { if (!n.is_read) onRead(n.id) }}>
                {view.openLabel}
              </Link>
            )}
            {!n.is_read && <button className="btn btn-subtle" disabled={busy} onClick={() => onRead(n.id)}>{text.markRead}</button>}
          </div>
        )}
      </div>
    </li>
  )
}