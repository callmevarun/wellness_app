import { useEffect, useRef, useState } from 'react' // state: is the phone menu open? effects and refs: focus and scroll handling
import { Outlet, useLocation } from 'react-router' // the slot where the current page appears; the address
import { useMe } from '../auth/session'
import { APP_NAME, text } from '../strings'
import { usePageTitle } from '../hooks/usePageTitle'
import AlertsBell from './AlertsBell.tsx'
import AppNav from './AppNav.tsx'
import ErrorBoundary from './ErrorBoundary.tsx'
import Icon from './Icon.tsx'
import LogoutButton from './LogoutButton.tsx'
import Logo from './Logo.tsx' // the sprout mark
import OfflineBanner from './OfflineBanner.tsx'
import ThemeToggle from './ThemeToggle.tsx'

// The frame around every signed-in page: sidebar on a laptop, top bar plus slide-in menu on a phone.
// The Gate already guarantees that only a fully signed-in person gets here.
export default function AppShell() {
  const me = useMe()
  const [menuOpen, setMenuOpen] = useState(false)
  const role = me.data?.role
  const { pathname } = useLocation()
  const menuButton = useRef<HTMLButtonElement>(null) // the Menu button in the top bar
  const closeButton = useRef<HTMLButtonElement>(null) // the first thing inside the open drawer
  const content = useRef<HTMLElement>(null) // the page area
  const returnFocus = useRef(false) // true when the menu was closed on purpose, so focus should go back to the Menu button
  usePageTitle(content) // tab title from the page heading, and focus to the page after navigating

  const closeMenu = () => setMenuOpen(false) // used by links: the page change moves focus on its own
  const dismissMenu = () => { // used by Esc, the dark layer and the Close button: put focus back where it came from
    returnFocus.current = true
    setMenuOpen(false)
  }

  useEffect(() => {
    if (menuOpen) {
      closeButton.current?.focus() // move focus into the drawer, so a keyboard or screen reader user is inside it
    } else if (returnFocus.current) {
      returnFocus.current = false
      menuButton.current?.focus() // runs after the top bar is active again, which is why it is not done in the click handler
    }
  }, [menuOpen])

  useEffect(() => {
    document.documentElement.classList.toggle('menu-open', menuOpen) // shell.css stops the page behind from scrolling
    return () => document.documentElement.classList.remove('menu-open')
  }, [menuOpen])

  useEffect(() => {
    const wide = window.matchMedia('(min-width: 900px)') // the laptop layout has no drawer
    const onChange = () => setMenuOpen(false) // so rotating or resizing into it closes any open drawer
    wide.addEventListener('change', onChange)
    return () => wide.removeEventListener('change', onChange)
  }, [])

  return (
    // Escape closes the menu; keydown events bubble up from any button or link inside
    <div className="shell" onKeyDown={(e) => { if (e.key === 'Escape' && menuOpen) dismissMenu() }}>
      <a className="skip-link" href="#main" inert={menuOpen}>{text.skipToContent}</a> {/* keyboard users jump past the menu */}

      <header className="shell-topbar" inert={menuOpen}> {/* visible on phones only (see shell.css). inert: nothing behind the open drawer can be reached */}
        <span className="shell-brand"><Logo /> {APP_NAME}</span>
        <div className="shell-topbar-actions">
          <AlertsBell /> {/* unread alerts, visible without opening the menu */}
          <button
            ref={menuButton}
            type="button"
            className="shell-menu-btn"
            aria-expanded={menuOpen} // tells screen readers whether the menu is open
            aria-controls="app-menu" // ...and which element the button controls
            onClick={() => setMenuOpen(true)}
          >
            <Icon name="menu" size={18} /> {text.menu}
          </button>
        </div>
      </header>

      {/* One menu element for both layouts: a fixed sidebar on a laptop, a slide-in panel on a phone */}
      <aside id="app-menu" className={menuOpen ? 'shell-sidebar is-open' : 'shell-sidebar'}>
        <div className="shell-sidebar-head">
          <span className="shell-brand"><Logo /> {APP_NAME}</span>
          <button ref={closeButton} type="button" className="shell-close-btn" onClick={dismissMenu}>
            <Icon name="x" size={18} /> {text.closeMenu}
          </button>
        </div>

        <AppNav onNavigate={closeMenu} /> {/* tapping a link also closes the phone menu */}

        <div className="shell-account"> {/* pushed to the bottom and separated by a line */}
          <div>
            <div className="muted">{text.signedInAs}</div>
            <div className="shell-email">{me.data?.email}</div>
            {role && <span className="chip chip-info">{text.roles[role] ?? role}</span>}
          </div>
          <ThemeToggle />
          <LogoutButton /> {/* the one logout for every signed-in page */}
        </div>
      </aside>

      {menuOpen && <div className="shell-scrim" onClick={dismissMenu} aria-hidden="true" />} {/* dark layer behind the open phone menu; a tap on it closes the menu */}

      <main id="main" ref={content} className="shell-main" tabIndex={-1} inert={menuOpen}> {/* tabIndex -1 lets the skip link move focus here */}
        <OfflineBanner /> {/* only visible while the connection is lost */}
        <ErrorBoundary resetKey={pathname}> {/* a crash in one page keeps the sidebar and offers a way back */}
          <Outlet /> {/* the current page */}
        </ErrorBoundary>
      </main>
    </div>
  )
}