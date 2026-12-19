import { text } from '../strings'

const RADIUS = 26
const CIRCUMFERENCE = 2 * Math.PI * RADIUS // the length of the full circle, about 163

// A small progress ring: "done" out of "total", with the numbers in the middle.
export default function TodayRing({ done, total }: { done: number; total: number }) {
  const fraction = total === 0 ? 0 : done / total
  return (
    <svg className="icon" width={64} height={64} viewBox="0 0 64 64" role="img"
      aria-label={`${done} ${text.of} ${total} ${text.homeMealsReported}`}> {/* a screen reader hears the sentence, not the drawing */}
      <circle className="ring-track" cx={32} cy={32} r={RADIUS} /> {/* the grey full circle behind */}
      <circle className="ring-fill" cx={32} cy={32} r={RADIUS}
        strokeDasharray={`${CIRCUMFERENCE * fraction} ${CIRCUMFERENCE}`} // draw this much of the circle, leave the rest empty
        transform="rotate(-90 32 32)" /> {/* start at the top instead of the right */}
      <text className="ring-text" x={32} y={37} textAnchor="middle">{done}/{total}</text>
    </svg>
  )
}