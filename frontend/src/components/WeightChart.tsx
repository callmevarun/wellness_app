import { useEffect, useRef, useState } from 'react'
import { text } from '../strings'

interface Props {
  records: { weight_kg: string; recorded_at: string; corrected?: boolean }[] // as the API sends them (newest first, staff also get corrected ones)
  target: string | null // the goal's target weight, drawn as a dashed line
}

const DAY = 86_400_000 // milliseconds in a day
// The range buttons. "days: null" means everything. Daily weigh-ins make even the 1 week range worth drawing.
const RANGES = [
  { key: '1W', days: 7 }, { key: '1M', days: 30 }, { key: '3M', days: 90 }, { key: '1Y', days: 365 }, { key: 'ALL', days: null },
] as const
type RangeKey = (typeof RANGES)[number]['key']

const HEIGHT = 220
const PAD = { top: 14, right: 14, bottom: 30, left: 46 } // room around the plot for the axis labels

export default function WeightChart({ records, target }: Props) {
  const [range, setRange] = useState<RangeKey>('1M')
  const [width, setWidth] = useState(0) // the chart is drawn at the exact pixel width it gets, so text never shrinks on a phone
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const el = box.current
    if (!el) return
    const watcher = new ResizeObserver((entries) => { // runs on first draw and whenever the box changes size
      const w = entries[0]?.contentRect.width
      if (w) setWidth(Math.round(w))
    })
    watcher.observe(el)
    return () => watcher.disconnect() // stop watching when the chart leaves the screen
  }, [])

  // Oldest first, real entries only (a corrected entry was replaced by a newer one)
  const all = records
    .filter((r) => !r.corrected)
    .map((r) => ({ t: new Date(r.recorded_at).getTime(), kg: Number(r.weight_kg) }))
    .sort((a, b) => a.t - b.t)
  const days = RANGES.find((r) => r.key === range)?.days ?? null
  // The window ends at the latest weigh-in, not at "now", so a pause in weighing never leaves an empty chart
  const latest = all.length > 0 ? all[all.length - 1].t : 0
  const points = days === null ? all : all.filter((p) => p.t >= latest - days * DAY)

  const targetKg = target === null ? null : Number(target)
  const plotW = width - PAD.left - PAD.right
  const plotH = HEIGHT - PAD.top - PAD.bottom

  let svg = null
  if (width > 0 && points.length > 0) {
    const tMin = points[0].t
    const tMax = points[points.length - 1].t
    const values = targetKg === null ? points.map((p) => p.kg) : [...points.map((p) => p.kg), targetKg] // the target line must fit on the chart
    let lo = Math.min(...values)
    let hi = Math.max(...values)
    if (hi - lo < 2) { lo -= 1; hi += 1 } // a flat stretch still gets a readable scale
    const margin = (hi - lo) * 0.12 // breathing room above and below
    const yMin = lo - margin
    const yMax = hi + margin
    const x = (t: number) => PAD.left + (tMax === tMin ? plotW / 2 : ((t - tMin) / (tMax - tMin)) * plotW)
    const y = (kg: number) => PAD.top + (1 - (kg - yMin) / (yMax - yMin)) * plotH
    const ticks = [0, 1, 2, 3].map((i) => yMin + ((yMax - yMin) * i) / 3) // four evenly spaced horizontal guide lines
    const spanDays = (tMax - tMin) / DAY
    const dateText = (t: number) => new Date(t).toLocaleDateString('en-IN', spanDays > 200 ? { month: 'short', year: '2-digit' } : { day: 'numeric', month: 'short' })
    const line = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${x(p.t).toFixed(1)} ${y(p.kg).toFixed(1)}`).join(' ') // "M" = move to, "L" = line to
    const last = points[points.length - 1]
    svg = (
      <svg width={width} height={HEIGHT} role="img"
        aria-label={`${text.chartLabel}: ${points[0].kg} ${text.weightTo} ${last.kg} kg, ${points.length} ${points.length === 1 ? text.entryWord : text.entriesWord}`}>
        {ticks.map((v) => (
          <g key={v}>
            <line className="chart-grid" x1={PAD.left} x2={PAD.left + plotW} y1={y(v)} y2={y(v)} />
            <text className="chart-label" x={PAD.left - 8} y={y(v) + 4} textAnchor="end">{Number(v.toFixed(1))}</text>
          </g>
        ))}
        {targetKg !== null && (
          <g>
            <line className="chart-target" x1={PAD.left} x2={PAD.left + plotW} y1={y(targetKg)} y2={y(targetKg)} />
            <text className="chart-target-label" x={PAD.left + plotW} y={y(targetKg) - 6} textAnchor="end">{text.target} {targetKg} kg</text>
          </g>
        )}
        {points.length > 1 && <path className="chart-line" d={line} />}
        {points.length <= 45 && points.slice(0, -1).map((p) => ( // a dot per weigh-in, unless there are so many they would blur together
          <circle key={p.t} className="chart-dot" cx={x(p.t)} cy={y(p.kg)} r={3.5}>
            <title>{dateText(p.t)}: {p.kg} kg</title> {/* shown on hover */}
          </circle>
        ))}
        <circle className="chart-dot chart-dot-last" cx={x(last.t)} cy={y(last.kg)} r={5}> {/* the latest weight, filled in */}
          <title>{dateText(last.t)}: {last.kg} kg</title>
        </circle>
        <text className="chart-label" x={PAD.left} y={HEIGHT - 8} textAnchor="start">{dateText(tMin)}</text>
        {points.length > 2 && plotW > 360 && <text className="chart-label" x={x((tMin + tMax) / 2)} y={HEIGHT - 8} textAnchor="middle">{dateText((tMin + tMax) / 2)}</text>}
        {points.length > 1 && <text className="chart-label" x={PAD.left + plotW} y={HEIGHT - 8} textAnchor="end">{dateText(tMax)}</text>}
      </svg>
    )
  }

  return (
    <section className="card stack">
      <div className="row row-between">
        <h3>{text.chartLabel}</h3>
        <div className="tabs" role="group" aria-label={text.chartRange}>
          {RANGES.map((r) => (
            <button key={r.key} type="button" className="tab" aria-pressed={range === r.key} onClick={() => setRange(r.key)}>
              {text.chartRanges[r.key]}
            </button>
          ))}
        </div>
      </div>
      <div ref={box}>{svg}</div> {/* this box is measured, so the SVG always fits it */}
      {points.length === 0 && <p className="muted">{text.noChartData}</p>}
      {points.length === 1 && <p className="muted">{text.oneWeightNote}</p>}
    </section>
  )
}