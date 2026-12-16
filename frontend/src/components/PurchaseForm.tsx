import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { messagesFrom } from '../api/errors'
import { text } from '../strings'

interface Props {
  customerId: string
  assignmentId: string // which customer-product this purchase belongs to
  suggestedSize: string | null // the product's default pack size, if it has one
  onDone: () => void
}

const today = () => new Date().toLocaleDateString('en-CA') // local date as YYYY-MM-DD (the format a date box needs)

export default function PurchaseForm({ customerId, assignmentId, suggestedSize, onDone }: Props) {
  const queryClient = useQueryClient()
  const [count, setCount] = useState('1')
  const [size, setSize] = useState(suggestedSize ? String(Number(suggestedSize)) : '')
  const [date, setDate] = useState(today())
  // One key per opened form: a double tap sends the same key twice and Django records the purchase once
  const [key] = useState(() => crypto.randomUUID())

  const save = useMutation({
    mutationFn: () => api(`/api/inventory/customer-products/${assignmentId}/purchases/`, {
      method: 'POST',
      body: { package_count: Number(count), units_per_package: size, purchase_date: date, idempotency_key: key },
    }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['customer-products', customerId] })
      onDone()
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate()
  }

  return (
    <form className="stack" onSubmit={submit}>
      <p className="muted">{text.purchaseReminder}</p>
      <label className="field">
        {text.packCount}
        <input className="input" type="number" min={1} max={20} required value={count} onChange={(e) => setCount(e.target.value)} />
      </label>
      <label className="field">
        {text.packSize}
        <input className="input" inputMode="decimal" required value={size} onChange={(e) => setSize(e.target.value)} />
      </label>
      <label className="field">
        {text.purchaseDate}
        <input className="input" type="date" required max={today()} value={date} onChange={(e) => setDate(e.target.value)} />
      </label>
      {save.isError && <div className="error" role="alert">{messagesFrom(save.error).map((m) => <p key={m}>{m}</p>)}</div>}
      <div className="row">
        <button className="btn btn-primary" disabled={save.isPending}>{text.savePurchase}</button>
        <button type="button" className="btn btn-secondary" onClick={onDone}>{text.cancel}</button>
      </div>
    </form>
  )
}