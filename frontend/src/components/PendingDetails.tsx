import { useState } from 'react' // remembers what is typed
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ApiError } from '../api/client'
import { text } from '../strings'

interface Details { // the fields we use from /api/customers/me/
  first_name: string
  last_name: string
  phone: string
  details_complete: boolean // Django decides what "complete" means
}

function errorsFrom(error: Error): string[] { // field errors look like {"phone": ["..."]}
  if (error instanceof ApiError && error.status === 400) {
    return Object.values(error.data as Record<string, string[]>).flat() // all fields, one list
  }
  return [error.message]
}

function DetailsForm({ initial }: { initial: Details }) { // starts from what Django already has
  const queryClient = useQueryClient()
  const [first, setFirst] = useState(initial.first_name)
  const [last, setLast] = useState(initial.last_name)
  const [phone, setPhone] = useState(initial.phone)

  const save = useMutation({
    mutationFn: () => api<Details>('/api/customers/me/', { // PATCH: change part of a record
      method: 'PATCH', body: { first_name: first, last_name: last, phone },
    }),
    onSuccess: (saved) => queryClient.setQueryData(['my-details'], saved), // screen updates, no second request
  })

  function submit(event: FormEvent) {
    event.preventDefault() // no page reload
    save.mutate()
  }

  return (
    <form className="card stack" onSubmit={submit}>
      <p>{text.detailsIntro}</p>
      <label className="field">
        {text.firstName}
        <input className="input" autoComplete="given-name" required maxLength={150}
          value={first} onChange={(e) => setFirst(e.target.value)} />
      </label>
      <label className="field">
        {text.lastName}
        <input className="input" autoComplete="family-name" required maxLength={150}
          value={last} onChange={(e) => setLast(e.target.value)} />
      </label>
      <label className="field">
        {text.phone}
        {/* type="tel" opens the number keypad */}
        <input className="input" type="tel" autoComplete="tel" required maxLength={25}
          value={phone} onChange={(e) => setPhone(e.target.value)} />
      </label>
      {save.isError && (
        <div className="error" role="alert">
          {errorsFrom(save.error).map((message) => <p key={message}>{message}</p>)}
        </div>
      )}
      <button className="btn btn-primary" disabled={save.isPending}>{text.sendDetails}</button>
    </form>
  )
}

export default function PendingDetails() {
  const details = useQuery({ queryKey: ['my-details'], queryFn: () => api<Details>('/api/customers/me/') })

  if (details.data === undefined) { // still loading, or failed
    return details.isError
      ? <p className="error" role="alert">{details.error.message}</p>
      : <p className="muted">{text.loading}</p>
  }
  return details.data.details_complete
    ? <p>{text.status.PENDING}</p> // nothing left to do but wait
    : <DetailsForm initial={details.data} />
}