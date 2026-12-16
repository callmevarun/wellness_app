import { Navigate, Outlet, useLocation } from 'react-router' // redirect, child slot, current address
import { text } from '../strings'
import { pathFor, useMe } from './session'

export default function Gate() { // wraps every real screen
  const me = useMe()
  const { pathname } = useLocation() // for example "/login"

  if (me.data === undefined) { // no answer yet (null IS an answer)
    return (
      <main className="page stack">
        {me.isError ? (
          <>
            <p role="alert">{me.error.message}</p>
            <button className="btn btn-secondary" onClick={() => void me.refetch()}>{text.tryAgain}</button>
          </>
        ) : (
          <p className="muted">{text.loading}</p>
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