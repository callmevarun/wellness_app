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

// For a centre meal that was reported as "had at home" by mistake: sends "skipped", which gives the stock back.
function NotAtHome({ row }: { row: MealRow }) {
  const queryClient = useQueryClient()
  const undo = useMutation({
    mutationFn: () => api('/api/tracking/my/meals/', {
      method: 'POST', body: { schedule_id: row.schedule_id, consumption_date: row.consumption_date, status: 'SKIPPED' }, // no picks needed for a skip
    }),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['my-meals'] }),
        queryClient.invalidateQueries({ queryKey: ['my-stock'] }), // the scoops came back, so stock changed
      ])
    },
  })
  return (
    <>
      <button className="btn btn-secondary" disabled={undo.isPending} onClick={() => undo.mutate()}>{text.notAtHome}</button>
      {undo.isError && <div className="error" role="alert">{messagesFrom(undo.error).map((m) => <p key={m}>{m}</p>)}</div>}
    </>
  )
}

// The small status label on the right of a row. The WORD always shows, so colour is never the only clue.
function MealChip({ row }: { row: MealRow }) {
  if (row.status === 'CONSUMED') {
    return row.usually_at_centre
      ? <span className="chip chip-ok">{text.chipHadAtHome}</span> // a centre meal that was eaten at home instead
      : <span className="chip chip-ok">{text.chipTaken}</span>
  }
  if (row.status === 'SKIPPED' && !row.usually_at_centre) return <span className="chip chip-neutral">{text.chipSkipped}</span>
  if (row.usually_at_centre) return <span className="chip chip-neutral">{text.chipCentre}</span> // nothing to report
  return <span className="chip chip-warn">{text.chipNotReported}</span>
}

// One meal, drawn as a row of the Today card. "primary" marks the one meal she should report next.
export default function MealCard({ row, primary = false }: { row: MealRow; primary?: boolean }) {
  const [open, setOpen] = useState(false)
  const title = `${text.timeSlots[row.time_slot]} ${text.mealKinds[row.kind].toLowerCase()}`
  const taken = row.lines.map((l) => `${Number(l.quantity)} × ${l.product}`).join(', ')
  const pending = row.status === 'PENDING'

  return (
    <li className="meal-row stack">
      <div className="row row-between">
        <div>
          <strong>{title}</strong>
          <div className="muted">{row.scheduled_time}{row.status === 'CONSUMED' && taken && ` · ${taken}`}</div>
        </div>
        <MealChip row={row} />
      </div>
      {open ? (
        <Picker row={row} onDone={() => setOpen(false)} />
      ) : row.usually_at_centre && row.status !== 'CONSUMED' ? ( // nothing reported yet, or reported and then undone
        <button className="btn btn-secondary" onClick={() => setOpen(true)}>{text.hadAtHome}</button>
      ) : row.usually_at_centre ? ( // reported as "had at home": allow a change, or an undo
        <div className="row">
          <button className="btn btn-subtle" onClick={() => setOpen(true)}>{text.change}</button>
          <NotAtHome row={row} />
        </div>
      ) : (
        <button className={pending && primary ? 'btn btn-primary' : pending ? 'btn btn-secondary' : 'btn btn-subtle'} onClick={() => setOpen(true)}>
          {pending ? text.report : text.change}
        </button>
      )}
    </li>
  )
}