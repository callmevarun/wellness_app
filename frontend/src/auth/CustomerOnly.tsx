import { Navigate, Outlet } from 'react-router'
import { useMe } from './session'

export default function CustomerOnly() { // mirror of StaffOnly for customer pages
  const me = useMe()
  if (me.data?.role !== 'CUSTOMER') return <Navigate to="/" replace />
  return <Outlet />
}