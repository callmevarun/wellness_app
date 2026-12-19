import { text } from '../strings'

export interface Summary { // what the server sends as "summary"
  starting_weight: string | null
  current_weight: string | null
  target_weight: string | null
  change_since_start: string | null
  goal_type: string | null // WEIGHT_LOSS, WEIGHT_GAIN, LIFESTYLE or null
  goal_start_date: string | null
  goal_target_date: string | null
}

const num = (value: string | null) => (value === null ? null : Number(value)) // "78.50" becomes 78.5, no value stays null
const kg = (value: number | null) => (value === null ? '–' : `${Number(value.toFixed(1))} kg`) // 78.04999 shows as 78 kg

export default function WeightSummary({ summary }: { summary: Summary }) {
  const start = num(summary.starting_weight)
  const current = num(summary.current_weight)
  const target = num(summary.target_weight)
  const change = num(summary.change_since_start)
  const loss = summary.goal_type === 'WEIGHT_LOSS'
  const gain = summary.goal_type === 'WEIGHT_GAIN'

  // Progress runs from the starting weight (0%) to the target (100%). The same formula works for loss and gain,
  // because both the numerator and the denominator flip sign together.
  const hasGoal = start !== null && current !== null && target !== null && start !== target
  const fraction = hasGoal ? (current - start) / (target - start) : 0
  const percent = Math.round(Math.min(1, Math.max(0, fraction)) * 100) // never below 0 or above 100
  const reached = hasGoal && (loss ? current <= target : gain ? current >= target : false)
  const toward = change === null || change === 0 ? null : loss ? change < 0 : gain ? change > 0 : null // is the change in the direction of the goal?
  const toGo = hasGoal ? Math.abs(target - current) : 0
  const sign = change === null ? '' : change > 0 ? '+' : change < 0 ? '−' : ''

  return (
    <div className="card stack">
      <div className="row row-between">
        {summary.goal_type ? <strong>{text.goalTypes[summary.goal_type]}</strong> : <strong>{text.weightTitle}</strong>}
        {reached ? <span className="chip chip-ok">{text.goalReachedChip}</span>
          : toward === true ? <span className="chip chip-ok">{text.towardGoal}</span>
          : toward === false ? <span className="chip chip-neutral">{text.awayFromGoal}</span> /* grey on purpose: a gain on a gain goal is good news, and a loss on a loss goal too */
          : null}
      </div>
      <div className="stat-grid">
        <div><div className="muted">{text.starting}</div><div className="big-number">{kg(start)}</div></div>
        <div><div className="muted">{text.current}</div><div className="big-number">{kg(current)}</div></div>
        <div><div className="muted">{text.target}</div><div className="big-number">{kg(target)}</div></div>
      </div>
      {change !== null && <div>{sign}{Number(Math.abs(change).toFixed(1))} kg {text.sinceStart}</div>}
      {hasGoal && (
        <div className="stack">
          <progress className="bar" aria-label={text.goalProgress} value={percent} max={100} />
          <div className="muted">
            {`${percent}% ${text.ofTheWay} ${kg(target)}`}{!reached && ` · ${Number(toGo.toFixed(1))} kg ${text.toGo}`} {/* the "to go" part disappears once the goal is reached */}
          </div>
        </div>
      )}
      {summary.goal_target_date && (
        <div className="muted">{text.targetDate}: {new Date(summary.goal_target_date).toLocaleDateString('en-IN', { dateStyle: 'medium' })}</div>
      )}
    </div>
  )
}