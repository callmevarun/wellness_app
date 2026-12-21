import { useState } from 'react' // remembers which button was pressed
import type { FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { APPROVED_KEY, INACTIVE_KEY, PENDING_KEY, usePendingCustomers } from '../api/customerQueries'
import type { PendingCustomer } from '../api/customerQueries'
import { fieldErrors } from '../api/errors'
import { useToast } from '../hooks/useToast'
import { text } from '../strings'
import EmptyState from './EmptyState.tsx'
import Field, { FormErrors } from './Field.tsx'
import QueryError from './QueryError.tsx'
import { SkeletonList } from './Skeleton.tsx'
import SubmitButton from './SubmitButton.tsx'

function PendingCard({ customer }: { customer: PendingCustomer }) { // one person, one set of state
  const queryClient = useQueryClient()
  const toast = useToast()
  const [choice, setChoice] = useState<'APPROVED' | 'REJECTED' | null>(null) // null = nothing chosen yet
  const [reason, setReason] = useState('')
  const ready = customer.email_verified && customer.details_complete // Django enforces this too

  const decide = useMutation({
    mutationFn: () => api(`/api/customers/${customer.id}/status/`, { // backticks put the id into the address
      method: 'POST', body: { status: choice, reason },
    }),
    onSuccess: () => toast(choice === 'APPROVED' ? text.toastAccountApproved : text.toastAccountRejected),
    // onSettled runs after success OR failure: if the other parent already decided, the list still updates
    // refresh the lists: the person leaves Pending and joins Approved (or Inactive if rejected)
    onSettled: () => Promise.all([
      queryClient.invalidateQueries({ queryKey: PENDING_KEY }),
      queryClient.invalidateQueries({ queryKey: APPROVED_KEY }),
      queryClient.invalidateQueries({ queryKey: INACTIVE_KEY }), // a rejected person lands here
    ]),
  })

  function submit(event: FormEvent) {
    event.preventDefault() // no page reload
    if (decide.isPending) return // a second Enter or tap while saving does nothing
    decide.mutate()
  }
  const errors = fieldErrors(decide.error)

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
            <Field label={text.reason} errors={errors.reason}>
              <input className="input" required maxLength={1000} value={reason} onChange={(e) => setReason(e.target.value)} />
            </Field>
          )}
          <div className="row">
            <SubmitButton pending={decide.isPending}>{choice === 'APPROVED' ? text.confirmApprove : text.confirmReject}</SubmitButton>
            {/* type="button" stops this one submitting the form */}
            <button type="button" className="btn btn-secondary" onClick={() => setChoice(null)}>{text.cancel}</button>
          </div>
        </form>
      )}
      <FormErrors error={decide.error} shown={['reason']} />
    </li>
  )
}

export default function ApprovalQueue() {
  const pending = usePendingCustomers() // Django does the filtering

  return (
    <section className="stack">
      <h2>{text.queueTitle}</h2>
      {pending.isError && <QueryError error={pending.error} onRetry={() => void pending.refetch()} />}
      {pending.isPending && <SkeletonList rows={2} avatar />}
      {pending.data?.length === 0 && <EmptyState icon="circle-check" title={text.queueEmpty} hint={text.emptyQueueHint} />}
      <ul className="stack plain-list">
        {pending.data?.map((customer) => <PendingCard key={customer.id} customer={customer} />)} {/* key tracks each row */}
      </ul>
      <button className="btn btn-secondary" onClick={() => void pending.refetch()}>{text.refresh}</button>
    </section>
  )
}