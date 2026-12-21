import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { fieldErrors } from '../api/errors'
import { useToast } from '../hooks/useToast'
import { text } from '../strings'
import AssignmentCard from './AssignmentCard.tsx'
import type { Assignment } from './AssignmentCard.tsx'
import EmptyState from './EmptyState.tsx'
import Field, { FormErrors } from './Field.tsx'
import type { Product } from './ProductForm.tsx'
import QueryError from './QueryError.tsx'
import { SkeletonList } from './Skeleton.tsx'
import SubmitButton from './SubmitButton.tsx'

function AssignForm({ customerId, taken, onDone }: { customerId: string; taken: Set<string>; onDone: () => void }) {
  const queryClient = useQueryClient()
  const toast = useToast()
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
      toast(text.toastProductAssigned)
      onDone() // close the form: the new product is now in the list
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    if (assign.isPending) return // a second Enter or tap while saving does nothing
    assign.mutate()
  }
  const errors = fieldErrors(assign.error)

  return (
    <form className="card stack" onSubmit={submit}>
      <h3>{text.assignTitle}</h3>
      <Field label={text.chooseProduct} errors={errors.product_id}>
        <select className="input" required value={productId} onChange={(e) => setProductId(e.target.value)}>
          <option value="">{text.choose}</option>
          {options.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
      </Field>
      <Field label={text.peopleSharing} errors={errors.people_sharing}>
        <input className="input" type="number" min={1} max={10} required value={people} onChange={(e) => setPeople(e.target.value)} />
      </Field>
      <FormErrors error={assign.error} shown={['product_id', 'people_sharing']} />
      <div className="row">
        <SubmitButton pending={assign.isPending}>{text.assign}</SubmitButton>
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
      {list.isPending && <SkeletonList rows={2} />}
      {list.isError && <QueryError error={list.error} onRetry={() => void list.refetch()} />}
      {list.data?.length === 0 && !adding && <EmptyState icon="package" title={text.noAssigned} hint={text.emptyAssignedHint} />}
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