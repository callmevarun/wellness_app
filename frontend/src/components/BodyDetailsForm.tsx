import { useState } from 'react'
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

interface Body { // the parts of /api/customers/me/ this form uses
  date_of_birth: string | null
  age: number | null
  height_cm: string | null
}

function Form({ initial }: { initial: Body }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [dob, setDob] = useState(initial.date_of_birth ?? '')
  const [height, setHeight] = useState(initial.height_cm ? String(Number(initial.height_cm)) : '') // "172.0" shows as 172
  const save = useMutation({
    mutationFn: () => api<Body>('/api/customers/me/', {
      method: 'PATCH',
      body: { date_of_birth: dob === '' ? null : dob, height_cm: height === '' ? null : height }, // an empty box clears it
    }),
    onSuccess: (saved) => {
      queryClient.setQueryData(['my-body'], saved)
      toast(text.toastDetailsSaved) // replaces the old inline "Saved" line: it also stays visible if she scrolls away
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    if (save.isPending) return // a second Enter while saving does nothing
    save.mutate()
  }
  const errors = fieldErrors(save.error)

  return (
    <form className="card stack" onSubmit={submit}>
      <h3>{text.myDetails}</h3>
      <Field label={text.dateOfBirth} errors={errors.date_of_birth}>
        <input className="input" type="date" max={new Date().toLocaleDateString('en-CA')} value={dob} onChange={(e) => setDob(e.target.value)} />
      </Field>
      <Field label={text.heightCm} errors={errors.height_cm}>
        <input className="input" inputMode="decimal" value={height} onChange={(e) => setHeight(e.target.value)} />
      </Field>
      <FormErrors error={save.error} shown={['date_of_birth', 'height_cm']} />
      <SubmitButton pending={save.isPending}>{text.saveDetails}</SubmitButton>
    </form>
  )
}

export default function BodyDetailsForm() {
  const me = useQuery({ queryKey: ['my-body'], queryFn: () => api<Body>('/api/customers/me/') })
  if (me.data === undefined) return me.isError ? <QueryError error={me.error} onRetry={() => void me.refetch()} /> : <SkeletonList rows={1} />
  return <Form initial={me.data} /> // mounted only once the data is here, so the boxes start filled
}