import { Link, useSearchParams } from 'react-router' // the address holds which list is open
import { useApprovedCustomers, useInactiveCustomers, usePendingCustomers } from '../api/customerQueries'
import { text } from '../strings'
import ApprovalQueue from './ApprovalQueue.tsx'
import CustomerList from './CustomerList.tsx'

export default function StaffHome() {
  const [params] = useSearchParams()
  const tab = params.get('tab') // "pending", "inactive", or anything else (including the old "approved") for the main list
  const showPending = tab === 'pending'
  const showInactive = tab === 'inactive'
  const approved = useApprovedCustomers() // the same cached answers the lists below use, so no extra requests
  const pending = usePendingCustomers()
  const inactive = useInactiveCustomers(showInactive) // only fetched while its tab is open
  const approvedCount = approved.data?.length // undefined until the answer arrives
  const pendingCount = pending.data?.length ?? 0

  return (
    <>
      {!showPending && pendingCount > 0 && ( // a nudge, only while someone is waiting and not already on that tab
        <div className="notice notice-warn">
          <span>{pendingCount === 1 ? text.pendingBannerOne : `${pendingCount} ${text.pendingBannerMany}`}</span>
          <Link className="btn btn-primary" to="/?tab=pending">{text.reviewNow}</Link>
        </div>
      )}
      <nav className="tabs">
        {/* links, so the phone's Back button works; aria-current marks the open one */}
        <Link className="tab" to="/" aria-current={showPending || showInactive ? undefined : 'page'}>
          {text.approvedTab}{approvedCount !== undefined && <span className="badge">{approvedCount}</span>} {/* a count, not only a colour */}
        </Link>
        <Link className="tab" to="/?tab=pending" aria-current={showPending ? 'page' : undefined}>
          {text.pendingTab}{pendingCount > 0 && <span className="badge">{pendingCount}</span>}
        </Link>
        <Link className="tab" to="/?tab=inactive" aria-current={showInactive ? 'page' : undefined}>{text.inactiveTab}</Link>
      </nav>
      {showPending && <ApprovalQueue />}
      {showInactive && <CustomerList list={inactive} emptyText={text.inactiveEmpty} emptyHint={text.emptyInactiveHint} showStatus />} {/* mixed statuses, so show chips */}
      {!showPending && !showInactive && <CustomerList list={approved} emptyText={text.approvedEmpty} emptyHint={text.emptyApprovedHint} />}
    </>
  )
}