import type { IconName } from './Icon.tsx'
import { text } from '../strings'

// One alert exactly as /api/notifications/ sends it.
export interface Notice {
  id: string
  title: string
  message: string
  notification_type: string // CUSTOMER_REGISTRATION, LOW_STOCK, ...
  related_object_type: string
  related_object_id: string | null
  customer_id: string | null // the customer the alert is about (staff use it to open that customer)
  is_read: boolean
  created_at: string
}

// How one alert should look and where its "Open" button goes.
export interface NoticeView {
  icon: IconName
  label: string // a word for the category, so the icon is never the only clue
  important: boolean // true when somebody has to DO something, so it stands out from routine updates
  href: string | null // the screen the alert is about, or null when there is nowhere to go
  openLabel: string | null
}

export function describeNotice(n: Notice, role: string | undefined): NoticeView {
  const staff = role === 'STAFF'
  switch (n.notification_type) {
    case 'CUSTOMER_REGISTRATION': // a new customer is waiting for approval (sent to staff)
      return {
        icon: 'user-plus', label: text.noticeNewCustomer, important: true,
        href: n.customer_id ? `/customers/${n.customer_id}` : '/?tab=pending', openLabel: text.openReview,
      }
    case 'CUSTOMER_STATUS': // the customer's account was approved, rejected, suspended...
      return { icon: 'user-check', label: text.noticeStatus, important: false, href: null, openLabel: null }
    case 'LOW_STOCK':
      return staff
        ? { icon: 'triangle-alert', label: text.noticeLowStock, important: true,
            href: n.customer_id ? `/customers/${n.customer_id}?tab=products` : '/', openLabel: text.openProducts }
        : { icon: 'triangle-alert', label: text.noticeLowStock, important: true, href: '/stock', openLabel: text.openMyStock }
    case 'COACHING_MODE_REQUEST': // defined in the database, not created by the app yet
      return {
        icon: 'arrow-left-right', label: text.noticeCoachingRequest, important: true,
        href: n.customer_id ? `/customers/${n.customer_id}` : null, openLabel: n.customer_id ? text.openCustomer : null,
      }
    case 'COACHING_MODE_DECISION':
      return { icon: 'arrow-left-right', label: text.noticeCoachingDecision, important: false, href: null, openLabel: null }
    case 'DOSE_CORRECTED':
      return { icon: 'pencil', label: text.noticeDoseCorrected, important: false, href: null, openLabel: null }
    default: // GENERAL, or a type added later: still readable, just plain
      return { icon: 'info', label: text.noticeGeneral, important: false, href: null, openLabel: null }
  }
}

// "Today, 8:00 am", "Yesterday, 6:30 pm" or "12 Dec, 9:00 am".
export function formatWhen(iso: string): string {
  const when = new Date(iso)
  const now = new Date()
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)
  const day = (d: Date) => d.toLocaleDateString('en-CA') // "2026-12-20": easy to compare
  const time = when.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })
  if (day(when) === day(now)) return `${text.today}, ${time}`
  if (day(when) === day(yesterday)) return `${text.yesterday}, ${time}`
  return `${when.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}, ${time}`
}