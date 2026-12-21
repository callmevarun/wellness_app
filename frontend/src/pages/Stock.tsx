import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import EmptyState from '../components/EmptyState.tsx'
import QueryError from '../components/QueryError.tsx'
import { SkeletonList } from '../components/Skeleton.tsx'
import StockChip, { DaysLeft } from '../components/StockStatus.tsx'
import { text } from '../strings'

interface StockCard { // one product, as /api/inventory/my/stock/ sends it
  customer_product: string
  product: string
  status: string // ACTIVE or PAUSED
  low_stock_threshold_days: number
  consumption_unit: string
  total_remaining: string
  days_left: string | null
  days_left_pooled_label: string | null // set when the number covers every flavour of a type
  closed_count: number
  open_count: number
  packages: { state: string; remaining_quantity: string; original_quantity: string; purchase_date: string }[]
}

export default function Stock() {
  const stock = useQuery({ queryKey: ['my-stock'], queryFn: () => api<StockCard[]>('/api/inventory/my/stock/') })

  return (
    <div className="stack"> {/* the shell around this page already provides <main> */}
      <h1>{text.stockTitle}</h1>
      {stock.isPending && <SkeletonList rows={2} />}
      {stock.isError && <QueryError error={stock.error} onRetry={() => void stock.refetch()} />}
      {stock.data?.length === 0 && <EmptyState icon="boxes" title={text.emptyStockTitle} hint={text.stockEmpty} />}
      <ul className="stack plain-list">
        {stock.data?.map((card) => {
          const days = card.days_left === null ? null : Number(card.days_left)
          return (
            <li key={card.customer_product} className="card stack">
              <div className="row row-between">
                <strong>{card.product}</strong>
                <StockChip status={card.status} stock={Number(card.total_remaining)} daysLeft={days} threshold={card.low_stock_threshold_days} />
              </div>
              <div className="big-number">
                {Number(card.total_remaining)} <span className="muted">{card.consumption_unit} {text.left}</span>
              </div>
              <DaysLeft days={days} pooledLabel={card.days_left_pooled_label} />
              <div className="muted">
                {card.closed_count} {text.sealed} · {card.open_count} {text.opened}
              </div>
              {card.packages.map((p, i) => ( // oldest first, so the open one is on top
                <div key={i} className="stack"> {/* index key is fine: this list never reorders on screen */}
                  <div>{text.packState[p.state] ?? p.state}: {Number(p.remaining_quantity)} {text.of} {Number(p.original_quantity)}</div>
                  {/* <progress> is a built-in bar that screen readers understand */}
                  <progress className="bar" value={Number(p.remaining_quantity)} max={Number(p.original_quantity)} />
                </div>
              ))}
            </li>
          )
        })}
      </ul>
    </div>
  )
}