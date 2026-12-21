import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { messagesFrom } from '../api/errors'
import { text } from '../strings'
import EmptyState from './EmptyState.tsx'
import QueryError from './QueryError.tsx'
import { SkeletonList } from './Skeleton.tsx'

interface MealSchedule { // one row from /customers/<id>/meal-schedules/
  id: string
  kind: string
  time_slot: string
  scheduled_time: string
  usually_at_centre: boolean
  effective_until: string | null
}

interface NewSchedule {
  kind: string
  time_slot: string
  scheduled_time: string
  usually_at_centre: boolean
}

// The routine most customers follow: shake made at the centre in the morning, shake at home at night
const USUAL_PLAN: NewSchedule[] = [
  { kind: 'SHAKE', time_slot: 'MORNING', scheduled_time: '08:00', usually_at_centre: true },
  { kind: 'SHAKE', time_slot: 'NIGHT', scheduled_time: '21:00', usually_at_centre: false },
]

const today = () => new Date().toLocaleDateString('en-CA') // local date, YYYY-MM-DD

function ScheduleRow({ item, customerId }: { item: MealSchedule; customerId: string }) {
  const queryClient = useQueryClient()
  const [confirming, setConfirming] = useState(false)
  const end = useMutation({
    mutationFn: () => api(`/api/tracking/meal-schedules/${item.id}/end/`, { method: 'POST' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['meal-schedules', customerId] }),
  })
  return (
    <li className="card stack">
      <div><strong>{text.mealKinds[item.kind]} · {text.timeSlots[item.time_slot]} · {item.scheduled_time}</strong></div> {/* a block, so the button drops to its own line */}
      {item.usually_at_centre && <div className="muted">{text.atCentre}</div>}
      {item.effective_until ? ( // already ending: today's report is still allowed, so it stays visible until then
        <div className="muted">{text.endsOn} {item.effective_until}</div>
      ) : confirming ? (
        <div className="row">
          <button className="btn btn-primary" disabled={end.isPending} onClick={() => end.mutate()}>{text.confirmEnd}</button>
          <button className="btn btn-secondary" onClick={() => setConfirming(false)}>{text.cancel}</button>
        </div>
      ) : (
        <button className="btn btn-secondary" onClick={() => setConfirming(true)}>{text.endMeal}</button>
      )}
      {end.isError && <p className="error" role="alert">{end.error.message}</p>}
    </li>
  )
}

export default function MealPlan({ customerId }: { customerId: string }) {
  const queryClient = useQueryClient()
  const url = `/api/tracking/customers/${customerId}/meal-schedules/`
  const list = useQuery({ queryKey: ['meal-schedules', customerId], queryFn: () => api<MealSchedule[]>(url) })
  const [kind, setKind] = useState('SHAKE')
  const [slot, setSlot] = useState('NIGHT')
  const [time, setTime] = useState('21:00')
  const [centre, setCentre] = useState(false)

  // keep only plans still running (no end date, or an end date that is today or later)
  const current = (list.data ?? []).filter((s) => s.effective_until === null || s.effective_until >= today())

  const add = useMutation({
    mutationFn: async (plans: NewSchedule[]) => {
      for (const plan of plans) await api(url, { method: 'POST', body: plan }) // one after another, stop at the first failure
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['meal-schedules', customerId] }),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    add.mutate([{ kind, time_slot: slot, scheduled_time: time, usually_at_centre: centre }])
  }

  return (
    <section className="stack">
      <h2>{text.mealPlan}</h2>
      {list.isPending && <SkeletonList rows={2} />}
      {list.isError && <QueryError error={list.error} onRetry={() => void list.refetch()} />}
      {current.length === 0 && list.isSuccess && (
        <EmptyState icon="clipboard-list" title={text.noMeals}>
          <button className="btn btn-primary" disabled={add.isPending} onClick={() => add.mutate(USUAL_PLAN)}>{text.usualPlan}</button> {/* the next step, right where the emptiness is */}
        </EmptyState>
      )}
      <ul className="stack plain-list">
        {current.map((s) => <ScheduleRow key={s.id} item={s} customerId={customerId} />)}
      </ul>
      <form className="card stack" onSubmit={submit}>
        <h3>{text.addMeal}</h3>
        <label className="field">
          {text.mealKind}
          <select className="input" value={kind} onChange={(e) => setKind(e.target.value)}>
            {Object.entries(text.mealKinds).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
          </select>
        </label>
        <label className="field">
          {text.timeOfDay}
          <select className="input" value={slot} onChange={(e) => setSlot(e.target.value)}>
            {Object.entries(text.timeSlots).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
          </select>
        </label>
        <label className="field">
          {text.atTime}
          <input className="input" type="time" required value={time} onChange={(e) => setTime(e.target.value)} />
        </label>
        <label className="check">
          <input type="checkbox" checked={centre} onChange={(e) => setCentre(e.target.checked)} />
          {text.centreMeal}
        </label>
        {add.isError && <div className="error" role="alert">{messagesFrom(add.error).map((m) => <p key={m}>{m}</p>)}</div>}
        <button className="btn btn-primary" disabled={add.isPending}>{text.addToPlan}</button>
      </form>
    </section>
  )
}