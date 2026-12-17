import { useMe } from '../auth/session'
import CustomerNav from '../components/CustomerNav.tsx'
import TodayMeals from '../components/TodayMeals.tsx'
import StaffNav from '../components/StaffNav.tsx'
import StaffHome from '../components/StaffHome.tsx'
import LogoutButton from '../components/LogoutButton.tsx'
import { APP_NAME, text } from '../strings'

export default function Home() { // placeholder until the staff and customer screens exist
  const me = useMe()
  return (
    <main className="page stack">
      <h1>{APP_NAME}</h1>
      <p>{me.data?.email}</p>
      {me.data?.role === 'STAFF' ? (
        <>
          <StaffNav />
          <StaffHome /> {/* pending and approved accounts */}
        </>
      ) : (
        <>
          {me.data?.role === 'CUSTOMER' && <CustomerNav />}
          {me.data?.role === 'CUSTOMER' ? <TodayMeals /> : <p className="muted">{me.data && text.home[me.data.role]}</p>}
        </>
      )}
      <LogoutButton />
    </main>
  )
}