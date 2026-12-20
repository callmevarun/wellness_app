import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { fieldErrors } from '../api/errors'
import { useToast } from '../hooks/useToast'
import { text } from '../strings'
import Field, { FormErrors } from './Field.tsx'
import SubmitButton from './SubmitButton.tsx'

interface Props {
  customerId: string
  assignmentId: string // which customer-product this purchase belongs to
  suggestedSize: string | null // the product's default pack size, if it has one
  onDone: () => void
}

const today = () => new Date().toLocaleDateString('en-CA') // local date as YYYY-MM-DD (the format a date box needs)

export default function PurchaseForm({ customerId, assignmentId, suggestedSize, onDone }: Props) {
  const queryClient = useQueryClient()
  const toast = useToast()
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
      toast(text.toastStockAdded)
      onDone()
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    if (save.isPending) return // a second Enter or tap while saving does nothing
    save.mutate()
  }
  const errors = fieldErrors(save.error) // what the server said about each field

  return (
    <form className="stack" onSubmit={submit}>
      <p className="muted">{text.purchaseReminder}</p>
      <Field label={text.packCount} errors={errors.package_count}>
        <input className="input" type="number" min={1} max={20} required value={count} onChange={(e) => setCount(e.target.value)} />
      </Field>
      <Field label={text.packSize} errors={errors.units_per_package}>
        <input className="input" inputMode="decimal" required value={size} onChange={(e) => setSize(e.target.value)} />
      </Field>
      <Field label={text.purchaseDate} errors={errors.purchase_date}>
        <input className="input" type="date" required max={today()} value={date} onChange={(e) => setDate(e.target.value)} />
      </Field>
      <FormErrors error={save.error} shown={['package_count', 'units_per_package', 'purchase_date']} /> {/* anything not tied to a box above */}
      <div className="row">
        <SubmitButton pending={save.isPending}>{text.savePurchase}</SubmitButton>
        <button type="button" className="btn btn-secondary" onClick={onDone}>{text.cancel}</button>
      </div>
    </form>
  )
}