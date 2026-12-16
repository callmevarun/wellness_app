import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { messagesFrom } from '../api/errors'
import { text } from '../strings'

export interface Product { // one row from the products API
  id: string
  name: string
  product_type: string
  packaging_unit: string
  consumption_unit: string
  default_units_per_package: string | null // a string so decimals stay exact
  is_active: boolean
}

interface Props {
  product?: Product // present = editing, absent = adding
  onDone: () => void // tells the parent to close the form
}

export default function ProductForm({ product, onDone }: Props) {
  const queryClient = useQueryClient()
  // "?" and "??" give a starting value for each box: the product's, or a sensible default
  const [name, setName] = useState(product?.name ?? '')
  const [type, setType] = useState(product?.product_type ?? 'OTHER')
  const [packUnit, setPackUnit] = useState(product?.packaging_unit ?? 'tub')
  const [doseUnit, setDoseUnit] = useState(product?.consumption_unit ?? 'scoop')
  const [size, setSize] = useState(product?.default_units_per_package ? String(Number(product.default_units_per_package)) : '')

  const save = useMutation({
    mutationFn: () => api(product ? `/api/inventory/products/${product.id}/` : '/api/inventory/products/', {
      method: product ? 'PATCH' : 'POST', // PATCH changes part of a record, POST creates one
      body: {
        name, product_type: type, packaging_unit: packUnit, consumption_unit: doseUnit,
        default_units_per_package: size === '' ? null : size, // an empty box means "no default"
      },
    }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['products'] }) // reload the list
      onDone()
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate()
  }

  return (
    <form className="card stack" onSubmit={submit}>
      <label className="field">
        {text.productName}
        <input className="input" required maxLength={150} value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label className="field">
        {text.productType}
        <select className="input" value={type} onChange={(e) => setType(e.target.value)}>
          {Object.entries(text.productTypes).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </label>
      <label className="field">
        {text.packUnit}
        <input className="input" required maxLength={50} value={packUnit} onChange={(e) => setPackUnit(e.target.value)} />
      </label>
      <label className="field">
        {text.doseUnit}
        <input className="input" required maxLength={50} value={doseUnit} onChange={(e) => setDoseUnit(e.target.value)} />
      </label>
      <label className="field">
        {text.packSize}
        <input className="input" inputMode="decimal" value={size} onChange={(e) => setSize(e.target.value)} />
      </label>
      {save.isError && (
        <div className="error" role="alert">{messagesFrom(save.error).map((m) => <p key={m}>{m}</p>)}</div>
      )}
      <div className="row">
        <button className="btn btn-primary" disabled={save.isPending}>{text.saveProduct}</button>
        <button type="button" className="btn btn-secondary" onClick={onDone}>{text.cancel}</button>
      </div>
    </form>
  )
}