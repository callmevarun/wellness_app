import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import BodyDetailsForm from '../components/BodyDetailsForm.tsx'
import WeightChart from '../components/WeightChart.tsx'
import WeightSummary from '../components/WeightSummary.tsx'
import type { Summary } from '../components/WeightSummary.tsx'
import { text } from '../strings'

interface Weights {
  summary: Summary
  records: { id: string; weight_kg: string; recorded_at: string }[]
}

export default function Records() {
  const weights = useQuery({ queryKey: ['my-weights'], queryFn: () => api<Weights>('/api/tracking/my/weights/') })
  const last5 = (weights.data?.records ?? []).slice(0, 5) // the API sends newest first

  return (
    <div className="stack"> {/* the shell around this page already provides <main> */}
      <h1>{text.recordsTitle}</h1>
      {weights.isPending && <p className="muted">{text.loading}</p>}
      {weights.isError && <p className="error" role="alert">{weights.error.message}</p>}
      {weights.data && <WeightSummary summary={weights.data.summary} />}
      {weights.data && <WeightChart records={weights.data.records} target={weights.data.summary.target_weight} />}
      {weights.data && last5.length === 0 && <p className="muted">{text.noWeights}</p>}
      <ul className="stack plain-list">
        {last5.map((r) => (
          <li key={r.id} className="card row">
            <span>{new Date(r.recorded_at).toLocaleDateString('en-IN', { dateStyle: 'medium' })}</span>
            <strong>{Number(r.weight_kg)} kg</strong>
          </li>
        ))}
      </ul>
      <BodyDetailsForm />
    </div>
  )
}