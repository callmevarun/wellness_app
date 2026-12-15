import { useMe } from '../auth/session'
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
        <StaffHome /> // pending and approved accounts
      ) : (
        <p className="muted">{me.data && text.home[me.data.role]}</p>
      )}
      <LogoutButton />
    </main>
  )
}