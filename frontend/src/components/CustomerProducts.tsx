import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { messagesFrom } from '../api/errors'
import { text } from '../strings'
import type { Product } from './ProductForm.tsx'
import ProductManage from './ProductManage.tsx'
import type { PackageRow } from './ProductManage.tsx'
import PurchaseForm from './PurchaseForm.tsx'

interface Assignment { // one row from /customers/<id>/products/
  id: string
  product: Product
  status: string
  stock_in_hand: string
  people_sharing: number
  packages: PackageRow[]
}

function AssignmentCard({ item, customerId }: { item: Assignment; customerId: string }) {
  const [buying, setBuying] = useState(false)
  const stock = Number(item.stock_in_hand) // "60.00" becomes 60
  const finished = item.status === 'COMPLETED'
  return (
    <li className={finished ? 'card stack muted' : 'card stack'}> {/* a finished product looks faded */}
      <div><strong>{item.product.name}</strong></div>
      <div>{text.statusWord[item.status] ?? item.status} · {text.sharedBy} {item.people_sharing}</div>
      <div>{stock > 0 ? `${stock} ${item.product.consumption_unit} ${text.inStock}` : text.noStock}</div>
      {!finished && (buying ? (
        <PurchaseForm customerId={customerId} assignmentId={item.id}
          suggestedSize={item.product.default_units_per_package} onDone={() => setBuying(false)} />
      ) : (
        <button className="btn btn-secondary" onClick={() => setBuying(true)}>{text.recordPurchase}</button>
      ))}
      <ProductManage customerId={customerId} assignmentId={item.id} status={item.status} people={item.people_sharing} packages={item.packages} />
    </li>
  )
}

function AssignForm({ customerId, taken }: { customerId: string; taken: Set<string> }) {
  const queryClient = useQueryClient()
  const products = useQuery({ queryKey: ['products'], queryFn: () => api<Product[]>('/api/inventory/products/') })
  const [productId, setProductId] = useState('')
  const [people, setPeople] = useState('1')
  // only active products the customer doesn't already have
  const options = (products.data ?? []).filter((p) => p.is_active && !taken.has(p.id))

  const assign = useMutation({
    mutationFn: () => api(`/api/inventory/customers/${customerId}/products/`, {
      method: 'POST', body: { product_id: productId, people_sharing: Number(people) },
    }),
    onSuccess: async () => {
      setProductId('')
      await queryClient.invalidateQueries({ queryKey: ['customer-products', customerId] })
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    assign.mutate()
  }

  return (
    <form className="card stack" onSubmit={submit}>
      <h3>{text.assignTitle}</h3>
      <label className="field">
        {text.chooseProduct}
        <select className="input" required value={productId} onChange={(e) => setProductId(e.target.value)}>
          <option value="">{text.choose}</option>
          {options.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      </label>
      <label className="field">
        {text.peopleSharing}
        <input className="input" type="number" min={1} max={10} required value={people} onChange={(e) => setPeople(e.target.value)} />
      </label>
      {assign.isError && <div className="error" role="alert">{messagesFrom(assign.error).map((m) => <p key={m}>{m}</p>)}</div>}
      <button className="btn btn-primary" disabled={assign.isPending || productId === ''}>{text.assign}</button>
    </form>
  )
}

export default function CustomerProducts({ customerId }: { customerId: string }) {
  const list = useQuery({
    queryKey: ['customer-products', customerId], // one cache entry per customer
    queryFn: () => api<Assignment[]>(`/api/inventory/customers/${customerId}/products/`),
  })
  // a finished course can be assigned again, so only unfinished ones block a product
  const taken = new Set((list.data ?? []).filter((a) => a.status !== 'COMPLETED').map((a) => a.product.id))

  return (
    <section className="stack">
      <h2>{text.customerProducts}</h2>
      {list.isPending && <p className="muted">{text.loading}</p>}
      {list.isError && <p className="error" role="alert">{list.error.message}</p>}
      {list.data?.length === 0 && <p className="muted">{text.noAssigned}</p>}
      <ul className="stack plain-list">
        {list.data?.map((a) => <AssignmentCard key={a.id} item={a} customerId={customerId} />)}
      </ul>
      <AssignForm customerId={customerId} taken={taken} />
    </section>
  )
}