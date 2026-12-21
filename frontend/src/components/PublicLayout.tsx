import { useRef } from 'react'
import { Outlet, useLocation } from 'react-router'
import { usePageTitle } from '../hooks/usePageTitle'
import ErrorBoundary from './ErrorBoundary.tsx'
import OfflineBanner from './OfflineBanner.tsx'
import ThemeToggle from './ThemeToggle.tsx'

// Wraps the pages that have no sidebar (login, register, reset...). It holds only the theme toggle,
// which App.tsx used to draw above every screen. No logout here on purpose.
export default function PublicLayout() {
  const content = useRef<HTMLDivElement>(null)
  const { pathname } = useLocation()
  usePageTitle(content) // the tab title follows each page's heading
  return (
    <div ref={content} tabIndex={-1}> {/* tabIndex -1: focus can be moved here after navigating, but it is not a Tab stop */}
      <div className="page"><ThemeToggle /><OfflineBanner /></div>
      <ErrorBoundary resetKey={pathname}>
        <Outlet />
      </ErrorBoundary>
    </div>
  )
}