import { text } from '../strings'
import StatusChip from './StatusChip.tsx'
import type { HistoryRow } from './AccountStatus.tsx'

export interface Person { // one customer, as GET /api/customers/<id>/ sends it
  email: string
  first_name: string
  last_name: string
  phone: string
  approval_status: string
  coaching_mode: string
  registered_at: string
  status_history: HistoryRow[]
}

// The top card of a profile: who they are, their status, and how to reach them.
export default function CustomerSummary({ person: p }: { person: Person }) {
  const name = `${p.first_name} ${p.last_name}`.trim() || p.email // email if no name
  return (
    <section className="card stack">
      <div className="person">
        <span className="avatar" aria-hidden="true">{name.charAt(0).toUpperCase()}</span>
        <div>
          <h1>{name}</h1>
          <StatusChip status={p.approval_status} />
        </div>
      </div>
      <dl className="facts"> {/* a list of label and value pairs */}
        <div>
          <dt>{text.phoneLabel}</dt>
          <dd>{p.phone ? <a href={`tel:${p.phone}`}>{p.phone}</a> : text.notProvided}</dd> {/* tap to call on a phone */}
        </div>
        <div>
          <dt>{text.emailLabel}</dt>
          <dd><a href={`mailto:${p.email}`}>{p.email}</a></dd>
        </div>
        <div>
          <dt>{text.registered}</dt>
          <dd>{new Date(p.registered_at).toLocaleDateString('en-IN', { dateStyle: 'medium' })}</dd>
        </div>
        <div>
          <dt>{text.coaching}</dt>
          <dd>{text.coachingModes[p.coaching_mode] ?? p.coaching_mode}</dd>
        </div>
      </dl>
    </section>
  )
}