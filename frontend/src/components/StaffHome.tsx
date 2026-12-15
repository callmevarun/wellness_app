import { Link, useSearchParams } from 'react-router' // the address holds which list is open
import { text } from '../strings'
import ApprovalQueue from './ApprovalQueue.tsx'
import ApprovedList from './ApprovedList.tsx'

export default function StaffHome() {
  const [params] = useSearchParams()
  const showApproved = params.get('tab') === 'approved' // anything else means pending

  return (
    <>
      <nav className="tabs">
        {/* links, so the phone's Back button works; aria-current marks the open one */}
        <Link className="tab" to="/" aria-current={showApproved ? undefined : 'page'}>{text.pendingTab}</Link>
        <Link className="tab" to="/?tab=approved" aria-current={showApproved ? 'page' : undefined}>{text.approvedTab}</Link>
      </nav>
      {showApproved ? <ApprovedList /> : <ApprovalQueue />} {/* only the open list loads */}
    </>
  )
}