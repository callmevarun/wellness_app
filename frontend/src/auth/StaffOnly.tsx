import { Navigate, Outlet } from 'react-router'
import { useMe } from './session'

export default function StaffOnly() { // wraps routes that only staff should open
  const me = useMe()
  if (me.data?.role !== 'STAFF') return <Navigate to="/" replace /> // customers go home
  return <Outlet /> // staff continue to the child route
}