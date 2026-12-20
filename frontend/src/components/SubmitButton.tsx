import type { ReactNode } from 'react'
import { text } from '../strings'

interface Props {
  pending: boolean // true while the request is on its way
  children: ReactNode // the label shown normally, such as "Save weight"
  className?: string // the look; primary by default, btn btn-danger for a destructive step
}

// A submit button that says "Saving…" and ignores taps while the save is running.
export default function SubmitButton({ pending, children, className = 'btn btn-primary' }: Props) {
  return (
    <button type="submit" className={className} disabled={pending} aria-busy={pending}> {/* aria-busy tells a screen reader it is working */}
      {pending ? text.saving : children}
    </button>
  )
}