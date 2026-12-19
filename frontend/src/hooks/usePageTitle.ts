import { useEffect, useRef } from 'react'
import type { RefObject } from 'react'
import { useLocation } from 'react-router'
import { APP_NAME } from '../strings'

// Two things every screen needs for screen readers and for the browser tab:
// 1. the tab title follows the page's <h1> ("Asha K. · wellness_app"), even when that heading appears after data loads;
// 2. after moving to another page, keyboard focus goes to the page content, so a screen reader starts reading the new page.
export function usePageTitle(content: RefObject<HTMLElement | null>) {
  const { pathname } = useLocation() // changes when the person goes to another page (not when only ?search changes)
  const firstLoad = useRef(true)

  useEffect(() => {
    const box = content.current
    if (!box) return
    const update = () => {
      const heading = box.querySelector('h1')?.textContent?.trim()
      document.title = heading ? `${heading} · ${APP_NAME}` : APP_NAME
    }
    update()
    const watcher = new MutationObserver(update) // runs again when the heading appears or changes, e.g. after the customer's name loads
    watcher.observe(box, { childList: true, subtree: true, characterData: true })
    return () => watcher.disconnect()
  }, [pathname, content])

  useEffect(() => {
    if (firstLoad.current) { // on the very first load the browser already starts at the top, so don't grab focus
      firstLoad.current = false
      return
    }
    content.current?.focus() // the content box has tabIndex -1, so it can take focus without being a Tab stop
  }, [pathname, content])
}