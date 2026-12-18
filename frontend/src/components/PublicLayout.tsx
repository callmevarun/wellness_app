import { Outlet } from 'react-router'
import ThemeToggle from './ThemeToggle.tsx'

// Wraps the pages that have no sidebar (login, register, reset...). It holds only the theme toggle,
// which App.tsx used to draw above every screen. No logout here on purpose.
export default function PublicLayout() {
  return (
    <>
      <div className="page"><ThemeToggle /></div>
      <Outlet />
    </>
  )
}