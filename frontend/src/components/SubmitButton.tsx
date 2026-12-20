import type { ReactNode } from 'react'
import { text } from '../strings'

interface Props {
  pending: boolean // true while the request is on its way
  children: ReactNode // the label shown normally, such as "Save weight"
  className?: string // the look; primary by default, btn btn-danger for a destructive step
  pendingLabel?: string // what to say while working, when "Saving…" is the wrong word ("Logging in…")
}

// A submit button that says "Saving…" and ignores taps while the save is running.
export default function SubmitButton({ pending, children, className = 'btn btn-primary', pendingLabel }: Props) {
  return (
    <button type="submit" className={className} disabled={pending} aria-busy={pending}> {/* aria-busy tells a screen reader it is working */}
      {pending ? (pendingLabel ?? text.saving) : children}
    </button>
  )
}