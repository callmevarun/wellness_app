import { useState } from 'react' // remembers what is typed
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { fieldErrors } from '../api/errors'
import { useToast } from '../hooks/useToast'
import { text } from '../strings'
import Field, { FormErrors } from './Field.tsx'
import QueryError from './QueryError.tsx'
import { SkeletonList } from './Skeleton.tsx'
import SubmitButton from './SubmitButton.tsx'

interface Details { // the fields we use from /api/customers/me/
  first_name: string
  last_name: string
  phone: string
  details_complete: boolean // Django decides what "complete" means
}

function DetailsForm({ initial }: { initial: Details }) { // starts from what Django already has
  const queryClient = useQueryClient()
  const toast = useToast()
  const [first, setFirst] = useState(initial.first_name)
  const [last, setLast] = useState(initial.last_name)
  const [phone, setPhone] = useState(initial.phone)

  const save = useMutation({
    mutationFn: () => api<Details>('/api/customers/me/', { // PATCH: change part of a record
      method: 'PATCH', body: { first_name: first, last_name: last, phone },
    }),
    onSuccess: (saved) => {
      queryClient.setQueryData(['my-details'], saved) // screen updates, no second request
      toast(text.toastDetailsSent)
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault() // no page reload
    if (save.isPending) return // a second Enter while sending does nothing
    save.mutate()
  }
  const errors = fieldErrors(save.error)

  return (
    <form className="card stack" onSubmit={submit}>
      <p>{text.detailsIntro}</p>
      <Field label={text.firstName} errors={errors.first_name}>
        <input className="input" autoComplete="given-name" required maxLength={150}
          value={first} onChange={(e) => setFirst(e.target.value)} />
      </Field>
      <Field label={text.lastName} errors={errors.last_name}>
        <input className="input" autoComplete="family-name" required maxLength={150}
          value={last} onChange={(e) => setLast(e.target.value)} />
      </Field>
      <Field label={text.phone} errors={errors.phone}>
        {/* type="tel" opens the number keypad */}
        <input className="input" type="tel" autoComplete="tel" required maxLength={25}
          value={phone} onChange={(e) => setPhone(e.target.value)} />
      </Field>
      <FormErrors error={save.error} shown={['first_name', 'last_name', 'phone']} />
      <SubmitButton pending={save.isPending}>{text.sendDetails}</SubmitButton>
    </form>
  )
}

export default function PendingDetails() {
  const details = useQuery({ queryKey: ['my-details'], queryFn: () => api<Details>('/api/customers/me/') })

  if (details.data === undefined) { // still loading, or failed
    return details.isError
      ? <QueryError error={details.error} onRetry={() => void details.refetch()} />
      : <SkeletonList rows={1} />
  }
  return details.data.details_complete
    ? <p>{text.status.PENDING}</p> // nothing left to do but wait
    : <DetailsForm initial={details.data} />
}