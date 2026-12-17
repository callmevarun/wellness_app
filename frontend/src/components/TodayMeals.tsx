import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { text } from '../strings'
import MealCard from './MealCard.tsx'
import type { MealRow } from './MealCard.tsx'

export default function TodayMeals() {
  const meals = useQuery({ queryKey: ['my-meals'], queryFn: () => api<MealRow[]>('/api/tracking/my/meals/') })
  const rows = meals.data ?? []
  const days = [...new Set(rows.map((r) => r.consumption_date))].sort().reverse() // newest day first

  return (
    <section className="stack">
      <h2>{text.todayTitle}</h2>
      {meals.isPending && <p className="muted">{text.loading}</p>}
      {meals.isError && <p className="error" role="alert">{meals.error.message}</p>}
      {meals.isSuccess && rows.length === 0 && <p className="muted">{text.noPlanYet}</p>}
      {days.map((day, i) => (
        <div key={day} className="stack">
          {rows.length > 0 && <h3>{i === 0 ? text.today : text.yesterday}</h3>} {/* the two days are today and yesterday */}
          <ul className="stack plain-list">
            {rows.filter((r) => r.consumption_date === day).map((r) => <MealCard key={r.schedule_id + day} row={r} />)}
          </ul>
        </div>
      ))}
    </section>
  )
}