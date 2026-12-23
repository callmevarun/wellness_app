import { Navigate, Outlet, useLocation } from 'react-router' // redirect, child slot, current address
import QueryError from '../components/QueryError.tsx'
import { Skeleton } from '../components/Skeleton.tsx'
import { APP_NAME, text } from '../strings'
import Logo from '../components/Logo.tsx' // the sprout mark
import { pathFor, useMe } from './session'

export default function Gate() { // wraps every real screen
  const me = useMe()
  const { pathname } = useLocation() // for example "/login"

  if (me.data === undefined) { // no answer yet (null IS an answer)
    return (
      <main className="page stack">
        {me.isError ? (
          <QueryError error={me.error} onRetry={() => void me.refetch()} /> // couldn't reach the server: say why, offer a retry
        ) : (
          <div className="start" role="status"> {/* the very first screen: the app's name and a calm placeholder, not bare text */}
            <Logo size={64} /> {/* mark on the start-up screen */}
            <strong>{APP_NAME}</strong>
            <Skeleton width="12rem" height="0.9rem" />
            <span className="sr-only">{text.loading}</span>
          </div>
        )}
      </main>
    )
  }

  const target = pathFor(me.data) // where this person should be
  const signedIn = target === '/' // access state OK
  const authPage = ['/login', '/mfa', '/status', '/register', '/forgot-password'].includes(pathname)
  const visitorPage = me.data === null && ['/register', '/forgot-password'].includes(pathname)
  // signed in: any app page is fine, an auth page is not. Everyone else: only their own page.
  const allowed = signedIn ? !authPage : pathname === target || visitorPage
  if (!allowed) return <Navigate to={target} replace /> // replace: Back won't bounce them
  return <Outlet /> // right place: show the matching child route
}