import { text } from '../strings'

export interface Summary {
  starting_weight: string | null
  current_weight: string | null
  target_weight: string | null
  goal_type: string | null
}

const kg = (value: string | null) => (value === null ? '–' : `${Number(value)} kg`) // "78.50" becomes 78.5

export default function WeightSummary({ summary }: { summary: Summary }) {
  return (
    <div className="card stack">
      {summary.goal_type && <strong>{text.goalTypes[summary.goal_type]}</strong>}
      <div className="row">
        <div><div className="muted">{text.starting}</div>{kg(summary.starting_weight)}</div>
        <div><div className="muted">{text.current}</div>{kg(summary.current_weight)}</div>
        <div><div className="muted">{text.target}</div>{kg(summary.target_weight)}</div>
      </div>
    </div>
  )
}