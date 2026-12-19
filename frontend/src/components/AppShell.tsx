import { useState } from 'react' // remembers whether the phone menu is open
import { Outlet } from 'react-router' // the slot where the current page appears
import { useMe } from '../auth/session'
import { APP_NAME, text } from '../strings'
import AppNav from './AppNav.tsx'
import Icon from './Icon.tsx'
import LogoutButton from './LogoutButton.tsx'
import ThemeToggle from './ThemeToggle.tsx'

// The frame around every signed-in page: sidebar on a laptop, top bar plus slide-in menu on a phone.
// The Gate already guarantees that only a fully signed-in person gets here.
export default function AppShell() {
  const me = useMe()
  const [menuOpen, setMenuOpen] = useState(false)
  const closeMenu = () => setMenuOpen(false)
  const role = me.data?.role

  return (
    // Escape closes the menu; keydown events bubble up from any button or link inside
    <div className="shell" onKeyDown={(e) => { if (e.key === 'Escape') closeMenu() }}>
      <a className="skip-link" href="#main">{text.skipToContent}</a> {/* keyboard users jump past the menu */}

      <header className="shell-topbar"> {/* visible on phones only (see shell.css) */}
        <span className="shell-brand">{APP_NAME}</span>
        <button
          type="button"
          className="shell-menu-btn"
          aria-expanded={menuOpen} // tells screen readers whether the menu is open
          aria-controls="app-menu" // ...and which element the button controls
          onClick={() => setMenuOpen(true)}
        >
          <Icon name="menu" size={18} /> {text.menu}
        </button>
      </header>

      {/* One menu element for both layouts: a fixed sidebar on a laptop, a slide-in panel on a phone */}
      <aside id="app-menu" className={menuOpen ? 'shell-sidebar is-open' : 'shell-sidebar'}>
        <div className="shell-sidebar-head">
          <span className="shell-brand">{APP_NAME}</span>
          <button type="button" className="shell-close-btn" onClick={closeMenu}>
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

      {menuOpen && <div className="shell-scrim" onClick={closeMenu} aria-hidden="true" />} {/* dark layer behind the open phone menu; a tap on it closes the menu */}

      <main id="main" className="shell-main" tabIndex={-1}> {/* tabIndex -1 lets the skip link move focus here */}
        <Outlet /> {/* the current page */}
      </main>
    </div>
  )
}