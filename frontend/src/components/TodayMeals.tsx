import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { text } from '../strings'
import EmptyState from './EmptyState.tsx'
import MealCard from './MealCard.tsx'
import type { MealRow } from './MealCard.tsx'
import QueryError from './QueryError.tsx'
import { SkeletonList } from './Skeleton.tsx'
import TodayRing from './TodayRing.tsx'

export default function TodayMeals() {
  const meals = useQuery({ queryKey: ['my-meals'], queryFn: () => api<MealRow[]>('/api/tracking/my/meals/') })
  const rows = meals.data ?? []
  const days = [...new Set(rows.map((r) => r.consumption_date))].sort().reverse() // newest day first; the server sends today and yesterday
  const todayRows = rows.filter((r) => r.consumption_date === days[0])
  const yesterdayRows = days.length > 1 ? rows.filter((r) => r.consumption_date === days[1]) : []

  // The ring counts only the meals she is expected to report: the ones NOT usually made at the centre.
  // Centre meals are shown but never counted, because the app cannot know she was there.
  const homeRows = todayRows.filter((r) => !r.usually_at_centre)
  const reported = homeRows.filter((r) => r.status !== 'PENDING').length // taken or skipped both count as "reported"
  const next = homeRows.find((r) => r.status === 'PENDING') // the one big green button goes here
  const hasCentre = todayRows.some((r) => r.usually_at_centre)
  const yesterdayPending = yesterdayRows.filter((r) => !r.usually_at_centre && r.status === 'PENDING').length

  return (
    <section className="stack">
      {meals.isPending && <SkeletonList rows={3} />}
      {meals.isError && <QueryError error={meals.error} onRetry={() => void meals.refetch()} />}
      {meals.isSuccess && rows.length === 0 && <EmptyState icon="clipboard-list" title={text.emptyPlanTitle} hint={text.noPlanYet} />}
      {todayRows.length > 0 && (
        <div className="card stack">
          <div className="row">
            {homeRows.length > 0 && <TodayRing done={reported} total={homeRows.length} />} {/* no ring when nothing is hers to report */}
            <div>
              <h2>{text.today}</h2>
              <div className="muted">
                {homeRows.length === 0 ? text.allAtCentre
                  : reported === homeRows.length ? text.allReported
                  : `${reported} ${text.of} ${homeRows.length} ${text.homeMealsReported}`}
              </div>
            </div>
          </div>
          <ul className="meal-list">
            {todayRows.map((r) => <MealCard key={r.schedule_id + r.consumption_date} row={r} primary={r === next} />)}
          </ul>
          {hasCentre && <p className="muted">{text.centreNote}</p>} {/* said once here, not on every row */}
        </div>
      )}
      {yesterdayRows.length > 0 && (
        <details className="card"> {/* yesterday can still be corrected, but stays folded so the page is about today */}
          <summary>{text.yesterday}{yesterdayPending > 0 && ` · ${yesterdayPending} ${text.notReportedShort}`}</summary>
          <ul className="meal-list">
            {yesterdayRows.map((r) => <MealCard key={r.schedule_id + r.consumption_date} row={r} />)}
          </ul>
        </details>
      )}
    </section>
  )
}