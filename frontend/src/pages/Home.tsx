import { useMe } from '../auth/session'
import TodayMeals from '../components/TodayMeals.tsx'
import StaffHome from '../components/StaffHome.tsx'
import { text } from '../strings'

export default function Home() { // the menu, email and logout now live in the shell around this page
  const me = useMe()
  const role = me.data?.role
  return (
    <div className="stack">
      <h1>{role === 'STAFF' ? text.navCustomers : text.navHome}</h1> {/* a page title, not the app name: the sidebar already shows that */}
      {role === 'STAFF' && <StaffHome />} {/* pending and approved accounts */}
      {role === 'CUSTOMER' && <TodayMeals />}
      {role === 'TECH_ADMIN' && <p className="muted">{text.home.TECH_ADMIN}</p>}
    </div>
  )
}