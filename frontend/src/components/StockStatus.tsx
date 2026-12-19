import { text } from '../strings'

interface ChipProps {
  status: string // ACTIVE, PAUSED or COMPLETED
  stock: number // units left across all packs
  daysLeft: number | null // null when there is no schedule to estimate from
  threshold: number // "low" means this many days left or fewer (set per product; the server's alerts use the same number)
}

// One chip that answers "is this product OK?". The WORD always shows, so colour is never the only clue.
// The first matching rule wins, from "not in use" down to "all good".
export default function StockChip({ status, stock, daysLeft, threshold }: ChipProps) {
  if (status === 'COMPLETED') return <span className="chip chip-neutral">{text.finished}</span>
  if (status === 'PAUSED') return <span className="chip chip-neutral">{text.statusWord.PAUSED}</span>
  if (stock <= 0) return <span className="chip chip-danger">{text.stockNone}</span>
  if (daysLeft !== null && daysLeft <= threshold) return <span className="chip chip-warn">{text.stockLow}</span>
  return <span className="chip chip-ok">{text.stockOk}</span>
}

interface DaysProps {
  days: number | null
  pooledLabel: string | null // set when the number covers every flavour of a type, e.g. "Shakes"
  staff?: boolean // staff read "their", the customer reads "your"
}

// "About 6 days left", "Less than a day left", or nothing when it can't be estimated.
export function DaysLeft({ days, pooledLabel, staff = false }: DaysProps) {
  if (days === null) return null
  return (
    <div>
      {days < 1 ? text.lessThanDay : `${text.daysLeft} ${Math.floor(days)} ${text.daysWord}`} {/* floor: "6.7" days is shown as 6, never overpromising */}
      {pooledLabel && <span className="muted"> ({staff ? text.acrossAllStaff : text.acrossAll} {pooledLabel})</span>}
    </div>
  )
}