import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import ProductForm from '../components/ProductForm.tsx'
import type { Product } from '../components/ProductForm.tsx'
import StaffNav from '../components/StaffNav.tsx'
import { text } from '../strings'

function ProductCard({ product }: { product: Product }) {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const toggle = useMutation({ // retire or restore: the product is never deleted
    mutationFn: () => api(`/api/inventory/products/${product.id}/`, { method: 'PATCH', body: { is_active: !product.is_active } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['products'] }),
  })

  if (editing) return <li><ProductForm product={product} onDone={() => setEditing(false)} /></li>

  const size = product.default_units_per_package
  return (
    <li className={product.is_active ? 'card stack' : 'card stack muted'}> {/* retired ones look faded */}
      <strong>{product.name}</strong>
      <div>
        {text.productTypes[product.product_type]}
        {size && ` · ${Number(size)} ${product.consumption_unit} ${text.perPack}`} {/* Number() drops ".00" */}
        {!product.is_active && ` · ${text.retired}`} {/* a word, not only a colour */}
      </div>
      <div className="row">
        <button className="btn btn-secondary" onClick={() => setEditing(true)}>{text.editProduct}</button>
        <button className="btn btn-secondary" disabled={toggle.isPending} onClick={() => toggle.mutate()}>
          {product.is_active ? text.retire : text.restore}
        </button>
      </div>
      {toggle.isError && <p className="error" role="alert">{toggle.error.message}</p>}
    </li>
  )
}

export default function Products() {
  const [adding, setAdding] = useState(false)
  const products = useQuery({ queryKey: ['products'], queryFn: () => api<Product[]>('/api/inventory/products/') })
  // active products first, retired ones after (false sorts before true)
  const sorted = [...(products.data ?? [])].sort((a, b) => Number(!a.is_active) - Number(!b.is_active))

  return (
    <main className="page stack">
      <StaffNav />
      <h1>{text.productsTitle}</h1>
      {adding ? (
        <ProductForm onDone={() => setAdding(false)} />
      ) : (
        <button className="btn btn-primary" onClick={() => setAdding(true)}>{text.addProduct}</button>
      )}
      {products.isPending && <p className="muted">{text.loading}</p>}
      {products.isError && <p className="error" role="alert">{products.error.message}</p>}
      {products.data?.length === 0 && <p className="muted">{text.noProducts}</p>}
      <ul className="stack plain-list">
        {sorted.map((product) => <ProductCard key={product.id} product={product} />)}
      </ul>
    </main>
  )
}