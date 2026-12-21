import { useQuery } from '@tanstack/react-query'
import { Link, useParams, useSearchParams } from 'react-router' // the address holds the id and which tab is open
import { api } from '../api/client'
import AccountStatus from '../components/AccountStatus.tsx'
import BodyAndGoal from '../components/BodyAndGoal.tsx'
import CustomerProducts from '../components/CustomerProducts.tsx'
import CustomerSummary from '../components/CustomerSummary.tsx'
import QueryError from '../components/QueryError.tsx'
import { SkeletonList } from '../components/Skeleton.tsx'
import type { Person } from '../components/CustomerSummary.tsx'
import MealCorrect from '../components/MealCorrect.tsx'
import MealPlan from '../components/MealPlan.tsx'
import { text } from '../strings'

const TABS = ['weight', 'products', 'meals'] as const
const BACK_TO: Record<string, string> = { APPROVED: '/', PENDING: '/?tab=pending', REJECTED: '/?tab=inactive', SUSPENDED: '/?tab=inactive' } // "back" returns to the list this person belongs to

export default function Customer() {
  const { id } = useParams() // string | undefined
  const [params] = useSearchParams()
  const asked = params.get('tab')
  const tab = TABS.find((t) => t === asked) ?? 'weight' // anything unknown opens the first tab
  const person = useQuery({
    queryKey: ['customer', id],
    queryFn: () => api<Person>(`/api/customers/${id}/`),
    enabled: id !== undefined, // don't ask until we have an id
  })
  const p = person.data
  // the most recent reason given for the current status (the history is newest first)
  const reason = p?.status_history.find((row) => row.new_status === p.approval_status)?.reason

  return (
    <div className="stack"> {/* the shell around this page already provides <main> */}
      <Link to={p ? (BACK_TO[p.approval_status] ?? '/') : '/'}>{text.backToCustomers}</Link>
      {person.isPending && <SkeletonList rows={2} avatar />}
      {person.isError && <QueryError error={person.error} onRetry={() => void person.refetch()} />} {/* an unknown id says "We couldn't find that" */}
      {p && id && (
        <>
          <CustomerSummary person={p} />
          {p.approval_status === 'APPROVED' ? (
            <>
              <nav className="tabs">
                {TABS.map((t) => (
                  <Link key={t} className="tab" to={`/customers/${id}?tab=${t}`} aria-current={tab === t ? 'page' : undefined}>
                    {text.customerTabs[t]}
                  </Link>
                ))}
              </nav>
              {tab === 'weight' && <BodyAndGoal customerId={id} />}
              {tab === 'products' && <CustomerProducts customerId={id} />}
              {tab === 'meals' && <><MealPlan customerId={id} /><MealCorrect customerId={id} /></>}
            </>
          ) : (
            <div className="card stack"> {/* weight, products and meals exist only for approved people, so explain what this status means */}
              <p>
                {p.approval_status === 'PENDING' && text.pendingProfileNote}
                {p.approval_status === 'REJECTED' && text.rejectedNote}
                {p.approval_status === 'SUSPENDED' && text.suspendedNote}
              </p>
              {reason && <p className="muted">{text.reasonWas} {reason}</p>}
              {p.approval_status === 'PENDING' && <Link className="btn btn-primary" to="/?tab=pending">{text.reviewInPending}</Link>}
            </div>
          )}
          <AccountStatus customerId={id} status={p.approval_status} history={p.status_history} /> {/* suspend or reinstate, and the history: kept at the bottom, away from daily actions */}
        </>
      )}
    </div>
  )
}