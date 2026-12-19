import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { messagesFrom } from '../api/errors'
import { text } from '../strings'
import WeightChart from './WeightChart.tsx'
import WeightSummary from './WeightSummary.tsx'
import type { Summary } from './WeightSummary.tsx'

interface Weights {
  summary: Summary
  records: { id: string; weight_kg: string; recorded_at: string; notes: string; corrected: boolean }[]
}
function WeightRow({ record, customerId }: { record: Weights['records'][number]; customerId: string }) {
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const [kg, setKg] = useState(String(Number(record.weight_kg)))
  const [why, setWhy] = useState('')
  const fix = useMutation({
    mutationFn: () => api(`/api/tracking/weights/${record.id}/correct/`, { method: 'POST', body: { weight_kg: kg, note: why } }),
    onSuccess: async () => {
      await Promise.all([queryClient.invalidateQueries({ queryKey: ['weights', customerId] }), queryClient.invalidateQueries({ queryKey: ['goals', customerId] })])
      setOpen(false)
    },
  })
  function submit(event: FormEvent) { event.preventDefault(); fix.mutate() }
  return (
    <li className="card stack">
      <div className="row">
        <span>{new Date(record.recorded_at).toLocaleDateString('en-IN', { dateStyle: 'medium' })}{record.notes && ` · ${record.notes}`}</span>
        <strong>{Number(record.weight_kg)} kg</strong>
      </div>
      {open ? (
        <form className="stack" onSubmit={submit}>
          <label className="field">
            {text.weightKg}
            <input className="input" inputMode="decimal" required value={kg} onChange={(e) => setKg(e.target.value)} />
          </label>
          <label className="field">
            {text.reason}
            <input className="input" required maxLength={500} value={why} onChange={(e) => setWhy(e.target.value)} />
          </label>
          {fix.isError && <div className="error" role="alert">{messagesFrom(fix.error).map((m) => <p key={m}>{m}</p>)}</div>}
          <div className="row">
            <button className="btn btn-primary" disabled={fix.isPending}>{text.saveCorrection}</button>
            <button type="button" className="btn btn-secondary" onClick={() => setOpen(false)}>{text.cancel}</button>
          </div>
        </form>
      ) : (
        <button className="btn btn-secondary" onClick={() => setOpen(true)}>{text.correctWeight}</button>
      )}
    </li>
  )
}

interface Goal { id: string; goal_type: string; status: string }
interface Body { age: number | null; height_cm: string | null }

export default function BodyAndGoal({ customerId }: { customerId: string }) {
  const queryClient = useQueryClient()
  const weights = useQuery({ queryKey: ['weights', customerId], queryFn: () => api<Weights>(`/api/tracking/customers/${customerId}/weights/`) })
  const goals = useQuery({ queryKey: ['goals', customerId], queryFn: () => api<Goal[]>(`/api/tracking/customers/${customerId}/goals/`) })
  const body = useQuery({ queryKey: ['customer', customerId], queryFn: () => api<Body>(`/api/customers/${customerId}/`) })
  const [kg, setKg] = useState('')
  const [note, setNote] = useState('')
  const [goalType, setGoalType] = useState('WEIGHT_LOSS')
  const [target, setTarget] = useState('')
  const [confirm, setConfirm] = useState<'COMPLETED' | 'CANCELLED' | null>(null)

  const refresh = () => Promise.all([
    queryClient.invalidateQueries({ queryKey: ['weights', customerId] }),
    queryClient.invalidateQueries({ queryKey: ['goals', customerId] }),
  ])
  const addWeight = useMutation({
    mutationFn: () => api(`/api/tracking/customers/${customerId}/weights/`, { method: 'POST', body: { weight_kg: kg, notes: note } }),
    onSuccess: async () => { setKg(''); setNote(''); await refresh() },
  })
  const addGoal = useMutation({
    mutationFn: () => api(`/api/tracking/customers/${customerId}/goals/`, { method: 'POST', body: { goal_type: goalType, target_weight: target } }),
    onSuccess: async () => { setTarget(''); await refresh() },
  })
  const active = (goals.data ?? []).find((g) => g.status === 'ACTIVE' && g.goal_type !== 'LIFESTYLE')
  const finish = useMutation({
    mutationFn: (status: string) => api(`/api/tracking/goals/${active?.id}/status/`, { method: 'POST', body: { status } }),
    onSuccess: async () => { setConfirm(null); await refresh() },
  })

  function submitWeight(event: FormEvent) { event.preventDefault(); addWeight.mutate() }
  function submitGoal(event: FormEvent) { event.preventDefault(); addGoal.mutate() }

  return (
    <section className="stack">
      <h2>{text.bodyAndGoal}</h2>
      {body.data && (
        <div className="muted">
          {text.age}: {body.data.age ?? '–'} · {text.height}: {body.data.height_cm ? `${Number(body.data.height_cm)} cm` : '–'}
        </div>
      )}
      {weights.data && <WeightSummary summary={weights.data.summary} />}
      {weights.data && <WeightChart records={weights.data.records} target={weights.data.summary.target_weight} />} {/* the history as a picture; the list further down is its text version */}

      <form className="card stack" onSubmit={submitWeight}>
        <h3>{text.recordWeight}</h3>
        <label className="field">
          {text.weightKg}
          <input className="input" inputMode="decimal" required value={kg} onChange={(e) => setKg(e.target.value)} />
        </label>
        <label className="field">
          {text.noteOptional}
          <input className="input" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
        </label>
        {addWeight.isError && <div className="error" role="alert">{messagesFrom(addWeight.error).map((m) => <p key={m}>{m}</p>)}</div>}
        <button className="btn btn-primary" disabled={addWeight.isPending}>{text.saveWeight}</button>
      </form>

      {active ? (
        <div className="card stack">
          <strong>{text.goalActive}: {text.goalTypes[active.goal_type]}</strong>
          {confirm ? (
            <div className="row">
              <button className="btn btn-primary" disabled={finish.isPending} onClick={() => finish.mutate(confirm)}>{text.yesSure}</button>
              <button className="btn btn-secondary" onClick={() => setConfirm(null)}>{text.cancel}</button>
            </div>
          ) : (
            <div className="row">
              <button className="btn btn-secondary" onClick={() => setConfirm('COMPLETED')}>{text.goalReached}</button>
              <button className="btn btn-secondary" onClick={() => setConfirm('CANCELLED')}>{text.cancelGoal}</button>
            </div>
          )}
          {finish.isError && <p className="error" role="alert">{finish.error.message}</p>}
        </div>
      ) : (
        <form className="card stack" onSubmit={submitGoal}>
          <h3>{text.setGoal}</h3>
          <label className="field">
            {text.goalKind}
            <select className="input" value={goalType} onChange={(e) => setGoalType(e.target.value)}>
              <option value="WEIGHT_LOSS">{text.goalTypes.WEIGHT_LOSS}</option>
              <option value="WEIGHT_GAIN">{text.goalTypes.WEIGHT_GAIN}</option>
            </select>
          </label>
          <label className="field">
            {text.targetKg}
            <input className="input" inputMode="decimal" required value={target} onChange={(e) => setTarget(e.target.value)} />
          </label>
          <p className="muted">{text.startsFromLatest}</p>
          {addGoal.isError && <div className="error" role="alert">{messagesFrom(addGoal.error).map((m) => <p key={m}>{m}</p>)}</div>}
          <button className="btn btn-primary" disabled={addGoal.isPending}>{text.saveGoal}</button>
        </form>
      )}

      <h3>{text.weightHistory}</h3>
      <ul className="stack plain-list">
        {(weights.data?.records ?? []).filter((r) => !r.corrected).slice(0, 10).map((r) => <WeightRow key={r.id} record={r} customerId={customerId} />)}
      </ul>
    </section>
  )
}