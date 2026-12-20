import { useState } from 'react' // remembers whether the confirm step is open
import type { FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { APPROVED_KEY, INACTIVE_KEY, PENDING_KEY } from '../api/customerQueries'
import { fieldErrors } from '../api/errors'
import { useToast } from '../hooks/useToast'
import { text } from '../strings'
import Field, { FormErrors } from './Field.tsx'
import StatusChip from './StatusChip.tsx'
import SubmitButton from './SubmitButton.tsx'

export interface HistoryRow { // one line of GET /api/customers/<id>/ "status_history"
  old_status: string
  new_status: string
  source: string
  changed_by: string | null
  changed_at: string
  reason: string
}

interface Props {
  customerId: string
  status: string
  history: HistoryRow[]
}

// What each current status offers. Django allows exactly these moves:
// Approved -> Suspended, Suspended -> Approved, Rejected -> Approved.
const OPEN_LABEL: Record<string, string> = { APPROVED: text.suspend, SUSPENDED: text.reinstate, REJECTED: text.approveInstead }
const CONFIRM_LABEL: Record<string, string> = { APPROVED: text.confirmSuspend, SUSPENDED: text.confirmReinstate, REJECTED: text.confirmApprove }
const HELP: Record<string, string> = { APPROVED: text.suspendWarning, SUSPENDED: text.reinstateHelp, REJECTED: text.approveHelp }

export default function AccountStatus({ customerId, status, history }: Props) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [asking, setAsking] = useState(false) // true while the "are you sure?" step shows
  const [reason, setReason] = useState('')
  const suspending = status === 'APPROVED' // the only move away from Approved
  const canChange = status in OPEN_LABEL // a Pending account is decided from the Pending tab instead

  const change = useMutation({
    mutationFn: () => api(`/api/customers/${customerId}/status/`, {
      method: 'POST', body: { status: suspending ? 'SUSPENDED' : 'APPROVED', reason }, // Django refuses a suspension without a reason
    }),
    onSuccess: async () => {
      toast(suspending ? text.toastAccountSuspended : status === 'SUSPENDED' ? text.toastAccountReinstated : text.toastAccountApproved)
      setAsking(false)
      setReason('')
      await Promise.all([ // the person moves between lists, so refresh the profile and every list
        queryClient.invalidateQueries({ queryKey: ['customer', customerId] }),
        queryClient.invalidateQueries({ queryKey: APPROVED_KEY }),
        queryClient.invalidateQueries({ queryKey: PENDING_KEY }),
        queryClient.invalidateQueries({ queryKey: INACTIVE_KEY }),
      ])
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault() // no page reload
    if (change.isPending) return // a second Enter or tap while saving does nothing
    change.mutate()
  }
  const errors = fieldErrors(change.error)

  return (
    <section className="card stack">
      <h2>{text.accountTitle}</h2>
      {canChange && (asking ? (
        <form className="stack" onSubmit={submit}>
          <p>{HELP[status]}</p>
          {suspending && ( // only a suspension needs a reason
            <Field label={text.reason} errors={errors.reason}>
              <input className="input" required maxLength={1000} value={reason} onChange={(e) => setReason(e.target.value)} />
            </Field>
          )}
          <FormErrors error={change.error} shown={['reason']} />
          <div className="row">
            <SubmitButton className={suspending ? 'btn btn-danger' : 'btn btn-primary'} pending={change.isPending}>{CONFIRM_LABEL[status]}</SubmitButton>
            <button type="button" className="btn btn-secondary" onClick={() => setAsking(false)}>{text.cancel}</button>
          </div>
        </form>
      ) : (
        <div className="row">
          <button className="btn btn-secondary" onClick={() => setAsking(true)}>{OPEN_LABEL[status]}</button>
        </div>
      ))}
      <details> {/* closed until tapped, so the page stays calm */}
        <summary>{text.accountHistory}</summary>
        <ul className="stack plain-list">
          {history.map((row) => (
            <li key={`${row.changed_at}-${row.new_status}`}>
              <div className="row">
                <StatusChip status={row.new_status} />
                <span className="muted">
                  {new Date(row.changed_at).toLocaleDateString('en-IN', { dateStyle: 'medium' })} · {text.by} {row.changed_by ?? text.sources[row.source] ?? row.source}
                </span>
              </div>
              {row.reason && <div className="muted">{text.reasonWas} {row.reason}</div>}
            </li>
          ))}
        </ul>
      </details>
    </section>
  )
}