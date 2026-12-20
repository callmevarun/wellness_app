import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { useToast } from '../hooks/useToast'
import { text } from '../strings'
import ProductForm from './ProductForm.tsx'
import type { Product } from './ProductForm.tsx'

// One product in the shop-wide list. "Remove" never deletes: it only stops the product being given to new customers.
export default function ProductCard({ product }: { product: Product }) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [editing, setEditing] = useState(false)
  const [confirming, setConfirming] = useState(false) // true while the "are you sure?" step shows
  const toggle = useMutation({ // remove or restore: the product is never deleted
    mutationFn: () => api(`/api/inventory/products/${product.id}/`, { method: 'PATCH', body: { is_active: !product.is_active } }),
    onSuccess: async () => {
      setConfirming(false)
      toast(product.is_active ? text.toastProductRemoved : text.toastProductRestored) // is_active still holds the value from before the change
      await queryClient.invalidateQueries({ queryKey: ['products'] })
    },
  })

  if (editing) return <li><ProductForm product={product} onDone={() => setEditing(false)} /></li>

  const size = product.default_units_per_package
  return (
    <li className={product.is_active ? 'card stack' : 'card stack muted'}> {/* removed ones look faded */}
      <div className="row row-between">
        <strong>{product.name}</strong>
        {!product.is_active && <span className="chip chip-neutral">{text.retired}</span>} {/* a word, not only a colour */}
      </div>
      <div className="row">
        <span className="chip chip-info">{text.productTypes[product.product_type] ?? product.product_type}</span>
        {size && <span className="muted">{Number(size)} {product.consumption_unit} {text.perPack}</span>} {/* Number() drops ".00" */}
      </div>
      {confirming ? (
        <div className="stack">
          <p>{text.removeCatalogueHelp}</p>
          <div className="row">
            <button className="btn btn-danger" disabled={toggle.isPending} onClick={() => toggle.mutate()}>{text.confirmRemoveProduct}</button>
            <button className="btn btn-secondary" onClick={() => setConfirming(false)}>{text.cancel}</button>
          </div>
        </div>
      ) : (
        <div className="row">
          <button className="btn btn-secondary" onClick={() => setEditing(true)}>{text.editProduct}</button>
          {product.is_active
            ? <button className="btn btn-secondary" onClick={() => setConfirming(true)}>{text.retire}</button> // asks first
            : <button className="btn btn-secondary" disabled={toggle.isPending} onClick={() => toggle.mutate()}>{text.restore}</button>}
        </div>
      )}
      {toggle.isError && <p className="error" role="alert">{toggle.error.message}</p>}
    </li>
  )
}