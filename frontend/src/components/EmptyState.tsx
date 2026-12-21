import type { ReactNode } from 'react'
import Icon from './Icon.tsx'
import type { IconName } from './Icon.tsx'

interface Props {
  icon?: IconName
  title: string // what is empty, in a few words
  hint?: string // what to do about it, or when it will fill up
  children?: ReactNode // an optional next-step button
}

// "Nothing here yet", with a reason and, where one exists, the button that fixes it.
export default function EmptyState({ icon = 'info', title, hint, children }: Props) {
  return (
    <div className="empty card">
      <Icon name={icon} size={28} />
      <strong>{title}</strong>
      {hint && <p className="muted">{hint}</p>}
      {children}
    </div>
  )
}