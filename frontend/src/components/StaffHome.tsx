import { Link, useSearchParams } from 'react-router' // the address holds which list is open
import { useApprovedCustomers, usePendingCustomers } from '../api/customerQueries'
import { text } from '../strings'
import ApprovalQueue from './ApprovalQueue.tsx'
import ApprovedList from './ApprovedList.tsx'

export default function StaffHome() {
  const [params] = useSearchParams()
  const showPending = params.get('tab') === 'pending' // anything else (including the old ?tab=approved) shows approved customers
  const approved = useApprovedCustomers() // the same cached answers the lists below use, so no extra requests
  const pending = usePendingCustomers()
  const approvedCount = approved.data?.length // undefined until the answer arrives
  const pendingCount = pending.data?.length ?? 0

  return (
    <>
      {!showPending && pendingCount > 0 && ( // a nudge, only while someone is waiting and only on the main list
        <div className="notice notice-warn">
          <span>{pendingCount === 1 ? text.pendingBannerOne : `${pendingCount} ${text.pendingBannerMany}`}</span>
          <Link className="btn btn-primary" to="/?tab=pending">{text.reviewNow}</Link>
        </div>
      )}
      <nav className="tabs">
        {/* links, so the phone's Back button works; aria-current marks the open one */}
        <Link className="tab" to="/" aria-current={showPending ? undefined : 'page'}>
          {text.approvedTab}{approvedCount !== undefined && <span className="badge">{approvedCount}</span>} {/* a count, not only a colour */}
        </Link>
        <Link className="tab" to="/?tab=pending" aria-current={showPending ? 'page' : undefined}>
          {text.pendingTab}{pendingCount > 0 && <span className="badge">{pendingCount}</span>}
        </Link>
      </nav>
      {showPending ? <ApprovalQueue /> : <ApprovedList />}
    </>
  )
}