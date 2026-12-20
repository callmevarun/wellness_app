import { useCallback, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { ToastContext } from '../hooks/useToast'
import { text } from '../strings'
import Icon from './Icon.tsx'

interface Toast { id: number; message: string }

const SHOW_FOR = 4500 // milliseconds a message stays on screen
const MAX_AT_ONCE = 3

// Wraps the whole app. Any screen can call useToast() to show a short "it worked" message at the bottom.
export default function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])
  const nextId = useRef(0) // a counter for telling messages apart

  const dismiss = useCallback((id: number) => setToasts((list) => list.filter((t) => t.id !== id)), [])
  const show = useCallback((message: string) => {
    const id = nextId.current++
    setToasts((list) => [...list.slice(-(MAX_AT_ONCE - 1)), { id, message }]) // keep the newest few; older ones make room
    window.setTimeout(() => dismiss(id), SHOW_FOR) // each message removes itself
  }, [dismiss])

  return (
    <ToastContext.Provider value={show}>
      {children}
      {/* This box is always on the page, so a screen reader is already listening when a message is added to it */}
      <div className="toasts" role="status" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className="toast">
            <Icon name="circle-check" size={18} />
            <span>{t.message}</span>
            <button type="button" className="toast-close" aria-label={text.dismiss} onClick={() => dismiss(t.id)}>
              <Icon name="x" size={16} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}