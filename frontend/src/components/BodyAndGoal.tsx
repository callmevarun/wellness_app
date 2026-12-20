import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { fieldErrors } from '../api/errors'
import { useToast } from '../hooks/useToast'
import { text } from '../strings'
import Field, { FormErrors } from './Field.tsx'
import SubmitButton from './SubmitButton.tsx'
import WeightChart from './WeightChart.tsx'
import WeightSummary from './WeightSummary.tsx'
import type { Summary } from './WeightSummary.tsx'

interface Weights {
  summary: Summary
  records: { id: string; weight_kg: string; recorded_at: string; notes: string; corrected: boolean }[]
}
function WeightRow({ record, customerId }: { record: Weights['records'][number]; customerId: string }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [open, setOpen] = useState(false)
  const [kg, setKg] = useState(String(Number(record.weight_kg)))
  const [why, setWhy] = useState('')
  const fix = useMutation({
    mutationFn: () => api(`/api/tracking/weights/${record.id}/correct/`, { method: 'POST', body: { weight_kg: kg, note: why } }),
    onSuccess: async () => {
      await Promise.all([queryClient.invalidateQueries({ queryKey: ['weights', customerId] }), queryClient.invalidateQueries({ queryKey: ['goals', customerId] })])
      toast(text.toastWeightCorrected)
      setOpen(false)
    },
  })
  function submit(event: FormEvent) {
    event.preventDefault()
    if (fix.isPending) return // a second Enter or tap while saving does nothing
    fix.mutate()
  }
  const errors = fieldErrors(fix.error)
  return (
    <li className="card stack">
      <div className="row">
        <span>{new Date(record.recorded_at).toLocaleDateString('en-IN', { dateStyle: 'medium' })}{record.notes && ` · ${record.notes}`}</span>
        <strong>{Number(record.weight_kg)} kg</strong>
      </div>
      {open ? (
        <form className="stack" onSubmit={submit}>
          <Field label={text.weightKg} errors={errors.weight_kg}>
            <input className="input" inputMode="decimal" required value={kg} onChange={(e) => setKg(e.target.value)} />
          </Field>
          <Field label={text.reason} errors={errors.note}>
            <input className="input" required maxLength={500} value={why} onChange={(e) => setWhy(e.target.value)} />
          </Field>
          <FormErrors error={fix.error} shown={['weight_kg', 'note']} />
          <div className="row">
            <SubmitButton pending={fix.isPending}>{text.saveCorrection}</SubmitButton>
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
  const toast = useToast()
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
    onSuccess: async () => { setKg(''); setNote(''); await refresh(); toast(text.toastWeightSaved) }, // the box empties, so the message confirms it was saved
  })
  const addGoal = useMutation({
    mutationFn: () => api(`/api/tracking/customers/${customerId}/goals/`, { method: 'POST', body: { goal_type: goalType, target_weight: target } }),
    onSuccess: async () => { setTarget(''); await refresh(); toast(text.toastGoalSet) },
  })
  const active = (goals.data ?? []).find((g) => g.status === 'ACTIVE' && g.goal_type !== 'LIFESTYLE')
  const finish = useMutation({
    mutationFn: (status: string) => api(`/api/tracking/goals/${active?.id}/status/`, { method: 'POST', body: { status } }),
    onSuccess: async () => { setConfirm(null); await refresh(); toast(text.toastGoalClosed) },
  })

  function submitWeight(event: FormEvent) {
    event.preventDefault()
    if (addWeight.isPending) return // a second Enter or tap while saving would record the weight twice
    addWeight.mutate()
  }
  function submitGoal(event: FormEvent) {
    event.preventDefault()
    if (addGoal.isPending) return
    addGoal.mutate()
  }
  const weightErrors = fieldErrors(addWeight.error)
  const goalErrors = fieldErrors(addGoal.error)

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
        <Field label={text.weightKg} errors={weightErrors.weight_kg}>
          <input className="input" inputMode="decimal" required value={kg} onChange={(e) => setKg(e.target.value)} />
        </Field>
        <Field label={text.noteOptional} errors={weightErrors.notes}>
          <input className="input" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
        <FormErrors error={addWeight.error} shown={['weight_kg', 'notes']} />
        <SubmitButton pending={addWeight.isPending}>{text.saveWeight}</SubmitButton>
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
          <FormErrors error={finish.error} shown={[]} />
        </div>
      ) : (
        <form className="card stack" onSubmit={submitGoal}>
          <h3>{text.setGoal}</h3>
          <Field label={text.goalKind} errors={goalErrors.goal_type}>
            <select className="input" value={goalType} onChange={(e) => setGoalType(e.target.value)}>
              <option value="WEIGHT_LOSS">{text.goalTypes.WEIGHT_LOSS}</option>
              <option value="WEIGHT_GAIN">{text.goalTypes.WEIGHT_GAIN}</option>
            </select>
          </Field>
          <Field label={text.targetKg} errors={goalErrors.target_weight}>
            <input className="input" inputMode="decimal" required value={target} onChange={(e) => setTarget(e.target.value)} />
          </Field>
          <p className="muted">{text.startsFromLatest}</p>
          <FormErrors error={addGoal.error} shown={['goal_type', 'target_weight']} />
          <SubmitButton pending={addGoal.isPending}>{text.saveGoal}</SubmitButton>
        </form>
      )}

      <h3>{text.weightHistory}</h3>
      <ul className="stack plain-list">
        {(weights.data?.records ?? []).filter((r) => !r.corrected).slice(0, 10).map((r) => <WeightRow key={r.id} record={r} customerId={customerId} />)}
      </ul>
    </section>
  )
}