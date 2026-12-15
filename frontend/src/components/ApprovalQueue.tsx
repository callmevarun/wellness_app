import { useState } from 'react' // remembers which button was pressed
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { text } from '../strings'

interface Pending { // one row from GET /api/customers/
  id: string
  email: string
  first_name: string
  last_name: string
  phone: string
  email_verified: boolean
  details_complete: boolean
}

function PendingCard({ customer }: { customer: Pending }) { // one person, one set of state
  const queryClient = useQueryClient()
  const [choice, setChoice] = useState<'APPROVED' | 'REJECTED' | null>(null) // null = nothing chosen yet
  const [reason, setReason] = useState('')
  const ready = customer.email_verified && customer.details_complete // Django enforces this too

  const decide = useMutation({
    mutationFn: () => api(`/api/customers/${customer.id}/status/`, { // backticks put the id into the address
      method: 'POST', body: { status: choice, reason },
    }),
    // onSettled runs after success OR failure: if the other parent already decided, the list still updates
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['pending-customers'] }),
  })

  function submit(event: FormEvent) {
    event.preventDefault() // no page reload
    decide.mutate()
  }

  return (
    <li className="card stack">
      <strong>{`${customer.first_name} ${customer.last_name}`.trim() || text.noName}</strong> {/* || covers blank */}
      <div>{customer.email}</div>
      {customer.phone && <a href={`tel:${customer.phone}`}>{customer.phone}</a>} {/* tap to call */}
      {!ready && <p className="muted">{text.notReady}</p>}

      {choice === null ? ( // first tap: choose
        <div className="row">
          <button className="btn btn-primary" disabled={!ready} onClick={() => setChoice('APPROVED')}>{text.approve}</button>
          <button className="btn btn-secondary" onClick={() => setChoice('REJECTED')}>{text.reject}</button>
        </div>
      ) : ( // second tap: confirm
        <form className="stack" onSubmit={submit}>
          {choice === 'REJECTED' && (
            <label className="field">
              {text.reason}
              <input className="input" required maxLength={1000} value={reason} onChange={(e) => setReason(e.target.value)} />
            </label>
          )}
          <div className="row">
            <button className="btn btn-primary" disabled={decide.isPending}>
              {choice === 'APPROVED' ? text.confirmApprove : text.confirmReject}
            </button>
            {/* type="button" stops this one submitting the form */}
            <button type="button" className="btn btn-secondary" onClick={() => setChoice(null)}>{text.cancel}</button>
          </div>
        </form>
      )}
      {decide.isError && <p className="error" role="alert">{decide.error.message}</p>}
    </li>
  )
}

export default function ApprovalQueue() {
  const pending = useQuery({
    queryKey: ['pending-customers'],
    queryFn: () => api<Pending[]>('/api/customers/?status=PENDING'), // Django does the filtering
  })

  return (
    <section className="stack">
      <h2>{text.queueTitle}</h2>
      {pending.isError && <p className="error" role="alert">{pending.error.message}</p>}
      {pending.isPending && <p className="muted">{text.loading}</p>}
      {pending.data?.length === 0 && <p className="muted">{text.queueEmpty}</p>}
      <ul className="stack plain-list">
        {pending.data?.map((customer) => <PendingCard key={customer.id} customer={customer} />)} {/* key tracks each row */}
      </ul>
      <button className="btn btn-secondary" onClick={() => void pending.refetch()}>{text.refresh}</button>
    </section>
  )
}