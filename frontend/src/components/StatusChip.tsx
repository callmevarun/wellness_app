import { text } from '../strings'

// Which chip colour each account status uses. The WORD always shows too, so colour is never the only clue.
const CHIP_CLASS: Record<string, string> = {
  PENDING: 'chip-warn', // needs a decision
  APPROVED: 'chip-ok',
  REJECTED: 'chip-danger',
  SUSPENDED: 'chip-neutral', // paused, not an error
}

export default function StatusChip({ status }: { status: string }) {
  return <span className={`chip ${CHIP_CLASS[status] ?? 'chip-neutral'}`}>{text.statusLabels[status] ?? status}</span>
}