import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { messagesFrom } from '../api/errors'
import { text } from '../strings'

interface Body { // the parts of /api/customers/me/ this form uses
  date_of_birth: string | null
  age: number | null
  height_cm: string | null
}

function Form({ initial }: { initial: Body }) {
  const queryClient = useQueryClient()
  const [dob, setDob] = useState(initial.date_of_birth ?? '')
  const [height, setHeight] = useState(initial.height_cm ? String(Number(initial.height_cm)) : '') // "172.0" shows as 172
  const save = useMutation({
    mutationFn: () => api<Body>('/api/customers/me/', {
      method: 'PATCH',
      body: { date_of_birth: dob === '' ? null : dob, height_cm: height === '' ? null : height }, // an empty box clears it
    }),
    onSuccess: (saved) => queryClient.setQueryData(['my-body'], saved),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate()
  }

  return (
    <form className="card stack" onSubmit={submit}>
      <h3>{text.myDetails}</h3>
      <label className="field">
        {text.dateOfBirth}
        <input className="input" type="date" max={new Date().toLocaleDateString('en-CA')} value={dob} onChange={(e) => setDob(e.target.value)} />
      </label>
      <label className="field">
        {text.heightCm}
        <input className="input" inputMode="decimal" value={height} onChange={(e) => setHeight(e.target.value)} />
      </label>
      {save.isError && <div className="error" role="alert">{messagesFrom(save.error).map((m) => <p key={m}>{m}</p>)}</div>}
      {save.isSuccess && <p role="status">{text.saved}</p>}
      <button className="btn btn-primary" disabled={save.isPending}>{text.saveDetails}</button>
    </form>
  )
}

export default function BodyDetailsForm() {
  const me = useQuery({ queryKey: ['my-body'], queryFn: () => api<Body>('/api/customers/me/') })
  if (me.data === undefined) return me.isError ? <p className="error" role="alert">{me.error.message}</p> : <p className="muted">{text.loading}</p>
  return <Form initial={me.data} /> // mounted only once the data is here, so the boxes start filled
}