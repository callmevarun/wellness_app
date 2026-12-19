import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { messagesFrom } from '../api/errors'
import { text } from '../strings'
import AssignmentCard from './AssignmentCard.tsx'
import type { Assignment } from './AssignmentCard.tsx'
import type { Product } from './ProductForm.tsx'

function AssignForm({ customerId, taken, onDone }: { customerId: string; taken: Set<string>; onDone: () => void }) {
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
      await queryClient.invalidateQueries({ queryKey: ['customer-products', customerId] })
      onDone() // close the form: the new product is now in the list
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
      <div className="row">
        <button className="btn btn-primary" disabled={assign.isPending || productId === ''}>{text.assign}</button>
        <button type="button" className="btn btn-secondary" onClick={onDone}>{text.cancel}</button>
      </div>
    </form>
  )
}

export default function CustomerProducts({ customerId }: { customerId: string }) {
  const [adding, setAdding] = useState(false) // is the "add a product" form open?
  const list = useQuery({
    queryKey: ['customer-products', customerId], // one cache entry per customer
    queryFn: () => api<Assignment[]>(`/api/inventory/customers/${customerId}/products/`),
  })
  const all = list.data ?? []
  const current = all.filter((a) => a.status !== 'COMPLETED') // active and paused
  const finished = all.filter((a) => a.status === 'COMPLETED') // history, tucked away below
  // a finished course can be assigned again, so only unfinished ones block a product
  const taken = new Set(current.map((a) => a.product.id))

  return (
    <section className="stack">
      <div className="row row-between">
        <h2>{text.customerProducts}</h2>
        {!adding && <button className="btn btn-primary" onClick={() => setAdding(true)}>{text.addProduct}</button>}
      </div>
      {adding && <AssignForm customerId={customerId} taken={taken} onDone={() => setAdding(false)} />}
      {list.isPending && <p className="muted">{text.loading}</p>}
      {list.isError && <p className="error" role="alert">{list.error.message}</p>}
      {list.data?.length === 0 && <p className="muted">{text.noAssigned}</p>}
      <ul className="stack plain-list">
        {current.map((a) => <AssignmentCard key={a.id} item={a} customerId={customerId} />)}
      </ul>
      {finished.length > 0 && (
        <details>
          <summary>{text.finishedProducts} ({finished.length})</summary>
          <ul className="stack plain-list">
            {finished.map((a) => <AssignmentCard key={a.id} item={a} customerId={customerId} />)}
          </ul>
        </details>
      )}
    </section>
  )
}