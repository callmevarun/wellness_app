import { Link, useLocation } from 'react-router' // Link goes to a page; useLocation says which page is open
import { useMe } from '../auth/session'
import { text } from '../strings'
import AlertsTab from './AlertsTab.tsx'
import Icon from './Icon.tsx'
import type { IconName } from './Icon.tsx'

interface Item {
  to: string // where the link goes
  label: string // the words on the link
  icon: IconName // the picture beside the words
  isCurrent: (path: string) => boolean // true when this link should look "selected" for the open address
}

const startsWith = (base: string) => (path: string) => path === base || path.startsWith(`${base}/`) // "/products" and "/products/5"

// One list per role. Changing the menu later means editing only these two lists.
const STAFF_ITEMS: Item[] = [
  { to: '/', label: text.navCustomers, icon: 'users', isCurrent: (p) => p === '/' || p.startsWith('/customers/') }, // a customer's profile belongs to this section
  { to: '/products', label: text.navProducts, icon: 'package', isCurrent: startsWith('/products') },
]
const CUSTOMER_ITEMS: Item[] = [
  { to: '/', label: text.navHome, icon: 'house', isCurrent: (p) => p === '/' },
  { to: '/stock', label: text.navStock, icon: 'boxes', isCurrent: startsWith('/stock') },
  { to: '/records', label: text.navRecords, icon: 'clipboard-list', isCurrent: startsWith('/records') },
]

export default function AppNav({ onNavigate }: { onNavigate?: () => void }) { // onNavigate lets the phone menu close after a tap
  const me = useMe()
  const { pathname } = useLocation() // for example "/customers/12"
  const role = me.data?.role
  const items = role === 'STAFF' ? STAFF_ITEMS : role === 'CUSTOMER' ? CUSTOMER_ITEMS : null // the technical admin uses /admin/, so no links
  if (items === null) return null // draw nothing at all

  return (
    <nav className="shell-nav" aria-label={text.mainNav}> {/* a label tells screen readers which navigation this is */}
      {items.map((item) => (
        <Link
          key={item.to}
          className="nav-link"
          to={item.to}
          aria-current={item.isCurrent(pathname) ? 'page' : undefined} // the CSS and screen readers both read this
          onClick={onNavigate}
        >
          <span className="nav-label"><Icon name={item.icon} />{item.label}</span> {/* icon and words kept together, so the badge sits at the far edge */}
        </Link>
      ))}
      <AlertsTab className="nav-link" icon="bell" onNavigate={onNavigate} /> {/* same unread badge as before, new look */}
    </nav>
  )
}