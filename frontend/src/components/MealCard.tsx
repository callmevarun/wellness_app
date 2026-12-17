import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { messagesFrom } from '../api/errors'
import { text } from '../strings'

export interface MealRow { // one meal on one day, from /api/tracking/my/meals/
  schedule_id: string
  kind: string
  time_slot: string
  scheduled_time: string
  consumption_date: string
  usually_at_centre: boolean
  status: string // PENDING, CONSUMED or SKIPPED
  people_count: number | null
  people_default: number
  choose_total: number // scoops per person to split between the options
  options: { customer_product: string; name: string; left: string }[]
  lines: { customer_product: string; product: string; quantity: string }[]
}

function Picker({ row, onDone }: { row: MealRow; onDone: () => void }) {
  const queryClient = useQueryClient()
  // one flavour dropdown per scoop; all start on the first flavour (the "3 of the same" case)
  const [scoops, setScoops] = useState<string[]>(() => Array(row.choose_total).fill(row.options[0]?.customer_product ?? ''))
  const [people, setPeople] = useState(row.people_count ?? row.people_default)

  const send = useMutation({
    mutationFn: (status: 'CONSUMED' | 'SKIPPED') => {
      const counts = new Map<string, number>() // flavour id -> number of scoops
      for (const id of scoops) counts.set(id, (counts.get(id) ?? 0) + 1)
      const picks = [...counts].map(([customer_product, quantity]) => ({ customer_product, quantity }))
      return api('/api/tracking/my/meals/', {
        method: 'POST',
        body: { schedule_id: row.schedule_id, consumption_date: row.consumption_date, status,
          ...(status === 'CONSUMED' ? { picks, people_count: people } : {}) },
      })
    },
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['my-meals'] }),
        queryClient.invalidateQueries({ queryKey: ['my-stock'] }), // stock just changed
      ])
      onDone()
    },
  })

  if (row.options.length === 0) return <p className="muted">{text.noFlavours}</p>

  return (
    <div className="stack">
      {scoops.map((id, i) => (
        <label key={i} className="field"> {/* index key is safe: the number of scoops never changes */}
          {text.scoop} {i + 1}
          <select className="input" value={id}
            onChange={(e) => setScoops(scoops.map((s, j) => (j === i ? e.target.value : s)))}>
            {row.options.map((o) => <option key={o.customer_product} value={o.customer_product}>{o.name}</option>)}
          </select>
        </label>
      ))}
      {row.people_default > 1 && (
        <label className="field">
          {text.madeFor}
          <input className="input" type="number" min={1} max={10} value={people} onChange={(e) => setPeople(Number(e.target.value))} />
        </label>
      )}
      {send.isError && <div className="error" role="alert">{messagesFrom(send.error).map((m) => <p key={m}>{m}</p>)}</div>}
      <div className="row">
        <button className="btn btn-primary" disabled={send.isPending} onClick={() => send.mutate('CONSUMED')}>{text.tookIt}</button>
        {!row.usually_at_centre && ( // a centre meal that was not taken at home needs no report at all
          <button className="btn btn-secondary" disabled={send.isPending} onClick={() => send.mutate('SKIPPED')}>{text.skipped}</button>
        )}
        <button className="btn btn-secondary" onClick={onDone}>{text.cancel}</button>
      </div>
    </div>
  )
}

export default function MealCard({ row }: { row: MealRow }) {
  const [open, setOpen] = useState(false)
  const title = `${text.timeSlots[row.time_slot]} ${text.mealKinds[row.kind].toLowerCase()}`
  const taken = row.lines.map((l) => `${Number(l.quantity)} × ${l.product}`).join(', ')

  return (
    <li className="card stack">
      <div><strong>{title}</strong> · {row.scheduled_time}</div>
      <div>{text.mealStatus[row.status]}{row.status === 'CONSUMED' && taken && `: ${taken}`}</div>
      {open ? (
        <Picker row={row} onDone={() => setOpen(false)} />
      ) : row.status === 'PENDING' && row.usually_at_centre ? (
        <>
          <p className="muted">{text.centreNote}</p>
          <button className="btn btn-secondary" onClick={() => setOpen(true)}>{text.hadAtHome}</button>
        </>
      ) : (
        <button className={row.status === 'PENDING' ? 'btn btn-primary' : 'btn btn-secondary'} onClick={() => setOpen(true)}>
          {row.status === 'PENDING' ? text.report : text.change}
        </button>
      )}
    </li>
  )
}