import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import CustomerNav from '../components/CustomerNav.tsx'
import { text } from '../strings'

interface StockCard { // one product, as /api/inventory/my/stock/ sends it
  customer_product: string
  product: string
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
    <main className="page stack">
      <CustomerNav />
      <h1>{text.stockTitle}</h1>
      {stock.isPending && <p className="muted">{text.loading}</p>}
      {stock.isError && <p className="error" role="alert">{stock.error.message}</p>}
      {stock.data?.length === 0 && <p className="muted">{text.stockEmpty}</p>}
      <ul className="stack plain-list">
        {stock.data?.map((card) => (
          <li key={card.customer_product} className="card stack">
            <strong>{card.product}</strong>
            <div>{Number(card.total_remaining)} {card.consumption_unit} {text.left}</div>
            {card.days_left !== null && (
              <div>
                {Number(card.days_left) < 1 ? text.lessThanDay : `${text.daysLeft} ${Math.floor(Number(card.days_left))} ${text.daysWord}`}
                {card.days_left_pooled_label && <span className="muted"> ({text.acrossAll} {card.days_left_pooled_label})</span>}
              </div>
            )}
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
        ))}
      </ul>
    </main>
  )
}