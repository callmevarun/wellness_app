import { useState } from 'react'
import { text } from '../strings'
import Icon from './Icon.tsx'

export default function ThemeToggle() {
  // index.html has already set the theme on <html>, so start from that
  const [theme, setTheme] = useState(document.documentElement.dataset.theme)

  function toggle() {
    const next = theme === 'dark' ? 'light' : 'dark'
    document.documentElement.dataset.theme = next // CSS reacts to this attribute
    try {
      localStorage.setItem('theme', next) // remember on this device
    } catch { /* storage blocked: the theme still works for this visit */ }
    setTheme(next) // redraw the button label
  }

  return (
    <button type="button" className="theme-toggle" onClick={toggle}>
      <Icon name={theme === 'dark' ? 'sun' : 'moon'} size={18} /> {/* shows what the button will switch TO */}
      {theme === 'dark' ? text.lightMode : text.darkMode}
    </button>
  )
}