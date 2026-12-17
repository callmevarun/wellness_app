import { NavLink } from 'react-router' // a Link that knows when it is the current page
import AlertsTab from './AlertsTab.tsx'
import { text } from '../strings'

export default function StaffNav() {
  return (
    <nav className="tabs">
      {/* "end" makes / match only the home page, not every address */}
      <NavLink className="tab" to="/" end>{text.navCustomers}</NavLink>
      <NavLink className="tab" to="/products">{text.navProducts}</NavLink>
      <AlertsTab />
    </nav>
  )
}