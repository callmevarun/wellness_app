import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { fieldErrors } from '../api/errors'
import { useToast } from '../hooks/useToast'
import { FLEXIBLE } from '../mealRecipes'
import { text } from '../strings'
import Field, { FormErrors } from './Field.tsx'
import type { Product } from './ProductForm.tsx'
import SubmitButton from './SubmitButton.tsx'

interface MealSchedule { id: string; kind: string; time_slot: string; scheduled_time: string }
interface Assignment { id: string; product: Product; status: string }

const today = () => new Date().toLocaleDateString('en-CA')

export default function MealCorrect({ customerId }: { customerId: string }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const schedules = useQuery({ queryKey: ['meal-schedules', customerId], queryFn: () => api<MealSchedule[]>(`/api/tracking/customers/${customerId}/meal-schedules/`) })
  const products = useQuery({ queryKey: ['customer-products', customerId], queryFn: () => api<Assignment[]>(`/api/inventory/customers/${customerId}/products/`) })
  const [open, setOpen] = useState(false)
  const [scheduleId, setScheduleId] = useState('')
  const [date, setDate] = useState(today())
  const [status, setStatus] = useState<'CONSUMED' | 'SKIPPED'>('CONSUMED')
  const [scoops, setScoops] = useState<string[]>([])
  const [people, setPeople] = useState('1')
  const [reason, setReason] = useState('')

  const meal = (schedules.data ?? []).find((s) => s.id === scheduleId)
  const recipe = meal ? FLEXIBLE[meal.kind] : undefined
  const options = (products.data ?? []).filter((a) => a.status === 'ACTIVE' && recipe && a.product.product_type === recipe.type)

  function chooseMeal(id: string) { // the number of scoop boxes depends on the meal, so reset them
    setScheduleId(id)
    const m = (schedules.data ?? []).find((s) => s.id === id)
    const r = m ? FLEXIBLE[m.kind] : undefined
    const first = (products.data ?? []).find((a) => a.status === 'ACTIVE' && r && a.product.product_type === r.type)
    setScoops(r && first ? Array(r.total).fill(first.id) : [])
  }

  const send = useMutation({
    mutationFn: () => {
      const counts = new Map<string, number>()
      for (const id of scoops) counts.set(id, (counts.get(id) ?? 0) + 1)
      return api('/api/tracking/meals/correct/', {
        method: 'POST',
        body: {
          schedule_id: scheduleId, consumption_date: date, status, reason,
          ...(status === 'CONSUMED' ? { picks: [...counts].map(([customer_product, quantity]) => ({ customer_product, quantity })), people_count: Number(people) } : {}),
        },
      })
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['customer-products', customerId] })
      toast(text.toastMealCorrected)
      setOpen(false); setReason('')
    },
  })
  function submit(event: FormEvent) {
    event.preventDefault()
    if (send.isPending) return // a second Enter while saving does nothing
    send.mutate()
  }
  const errors = fieldErrors(send.error)

  if (!open) return <button className="btn btn-secondary" onClick={() => setOpen(true)}>{text.correctMealDay}</button>

  return (
    <form className="card stack" onSubmit={submit}>
      <h3>{text.correctMealDay}</h3>
      <Field label={text.mealKind} errors={errors.schedule_id}>
        <select className="input" required value={scheduleId} onChange={(e) => chooseMeal(e.target.value)}>
          <option value="">{text.choose}</option>
          {(schedules.data ?? []).map((s) => <option key={s.id} value={s.id}>{text.mealKinds[s.kind]} · {text.timeSlots[s.time_slot]} · {s.scheduled_time}</option>)}
        </select>
      </Field>
      <Field label={text.dateLabel} errors={errors.consumption_date}>
        <input className="input" type="date" required max={today()} value={date} onChange={(e) => setDate(e.target.value)} />
      </Field>
      <Field label={text.whatHappened} errors={errors.status}>
        <select className="input" value={status} onChange={(e) => setStatus(e.target.value as 'CONSUMED' | 'SKIPPED')}>
          <option value="CONSUMED">{text.mealStatus.CONSUMED}</option>
          <option value="SKIPPED">{text.mealStatus.SKIPPED}</option>
        </select>
      </Field>
      {status === 'CONSUMED' && scoops.map((id, i) => (
        <Field key={i} label={`${text.scoop} ${i + 1}`}>
          <select className="input" value={id} onChange={(e) => setScoops(scoops.map((s, j) => (j === i ? e.target.value : s)))}>
            {options.map((a) => <option key={a.id} value={a.id}>{a.product.name}</option>)}
          </select>
        </Field>
      ))}
      {status === 'CONSUMED' && meal && options.length === 0 && <p className="muted">{text.noFlavours}</p>}
      {status === 'CONSUMED' && (
        <Field label={text.madeFor} errors={errors.people_count}>
          <input className="input" type="number" min={1} max={10} value={people} onChange={(e) => setPeople(e.target.value)} />
        </Field>
      )}
      <Field label={text.reason} errors={errors.reason}>
        <input className="input" required maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
      </Field>
      <FormErrors error={send.error} shown={['schedule_id', 'consumption_date', 'status', 'people_count', 'reason']} />
      <div className="row">
        <SubmitButton pending={send.isPending}>{text.saveCorrection}</SubmitButton>
        <button type="button" className="btn btn-secondary" onClick={() => setOpen(false)}>{text.cancel}</button>
      </div>
    </form>
  )
}