import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import BodyDetailsForm from '../components/BodyDetailsForm.tsx'
import EmptyState from '../components/EmptyState.tsx'
import QueryError from '../components/QueryError.tsx'
import { SkeletonList } from '../components/Skeleton.tsx'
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
      {weights.isPending && <SkeletonList rows={2} />}
      {weights.isError && <QueryError error={weights.error} onRetry={() => void weights.refetch()} />}
      {weights.data && <WeightSummary summary={weights.data.summary} />}
      {weights.data && <WeightChart records={weights.data.records} target={weights.data.summary.target_weight} />}
      {weights.data && last5.length === 0 && <EmptyState icon="clipboard-list" title={text.emptyWeightsTitle} hint={text.emptyWeightsHint} />}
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