import { NavLink } from 'react-router'
import AlertsTab from './AlertsTab.tsx'
import { text } from '../strings'

export default function CustomerNav() { // more tabs (Records) join this later
  return (
    <nav className="tabs">
      <NavLink className="tab" to="/" end>{text.navHome}</NavLink>
      <NavLink className="tab" to="/stock">{text.navStock}</NavLink>
      <NavLink className="tab" to="/records">{text.navRecords}</NavLink>
      <AlertsTab />
    </nav>
  )
}