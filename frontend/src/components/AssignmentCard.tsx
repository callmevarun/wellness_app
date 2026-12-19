import { useState } from 'react'
import { text } from '../strings'
import type { Product } from './ProductForm.tsx'
import ProductManage from './ProductManage.tsx'
import type { PackageRow } from './ProductManage.tsx'
import PurchaseForm from './PurchaseForm.tsx'
import StockChip, { DaysLeft } from './StockStatus.tsx'

export interface Assignment { // one row from /customers/<id>/products/
  id: string
  product: Product
  status: string
  stock_in_hand: string
  people_sharing: number
  low_stock_threshold_days: number
  days_left: string | null
  days_left_pooled_label: string | null
  packages: PackageRow[]
}

// One product a customer has: what matters at a glance, one main action, and the rarer actions tucked into "Manage".
export default function AssignmentCard({ item, customerId }: { item: Assignment; customerId: string }) {
  const [buying, setBuying] = useState(false)
  const stock = Number(item.stock_in_hand) // "60.00" becomes 60
  const finished = item.status === 'COMPLETED'
  const days = item.days_left === null ? null : Number(item.days_left)
  const inUse = item.packages.filter((p) => Number(p.remaining_quantity) > 0) // packs that still hold something
  const sealed = inUse.filter((p) => p.status === 'UNOPENED').length
  const opened = inUse.filter((p) => p.status === 'OPENED')
  const current = opened[0] // the pack being used now (the server lists oldest first)

  return (
    <li className={finished ? 'card stack muted' : 'card stack'}> {/* a finished product looks faded */}
      <div className="row row-between">
        <strong>{item.product.name}</strong>
        <StockChip status={item.status} stock={stock} daysLeft={days} threshold={item.low_stock_threshold_days} />
      </div>
      <div className="big-number">
        {stock} <span className="muted">{item.product.consumption_unit} {text.inStock}</span> {/* the one number she looks for */}
      </div>
      {!finished && <DaysLeft days={days} pooledLabel={item.days_left_pooled_label} staff />}
      <div className="muted">{sealed} {text.sealed} · {opened.length} {text.opened} · {text.sharedBy} {item.people_sharing}</div>
      {current && ( // a bar for the open pack; <progress> is understood by screen readers
        <div className="stack">
          <progress className="bar" aria-label={text.openPack} value={Number(current.remaining_quantity)} max={Number(current.original_quantity)} />
          <div className="muted">{text.openPack}: {Number(current.remaining_quantity)} {text.of} {Number(current.original_quantity)}</div>
        </div>
      )}
      {!finished && (buying ? (
        <PurchaseForm customerId={customerId} assignmentId={item.id}
          suggestedSize={item.product.default_units_per_package} onDone={() => setBuying(false)} />
      ) : (
        <div className="row">
          <button className="btn btn-secondary" onClick={() => setBuying(true)}>{text.recordPurchase}</button>
        </div>
      ))}
      <details> {/* the rarer actions stay out of the way until asked for */}
        <summary>{text.manage}</summary>
        <ProductManage customerId={customerId} assignmentId={item.id} status={item.status} people={item.people_sharing} packages={item.packages} />
      </details>
    </li>
  )
}