import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { api } from '../api/client'
import EmptyState from '../components/EmptyState.tsx'
import ProductCard from '../components/ProductCard.tsx'
import ProductForm from '../components/ProductForm.tsx'
import type { Product } from '../components/ProductForm.tsx'
import QueryError from '../components/QueryError.tsx'
import { SkeletonList } from '../components/Skeleton.tsx'
import { text } from '../strings'

export default function Products() {
  const [adding, setAdding] = useState(false)
  const [params, setParams] = useSearchParams()
  const show = params.get('show') === 'removed' ? 'removed' : params.get('show') === 'all' ? 'all' : 'active' // the open filter lives in the address
  const query = params.get('q') ?? ''
  const products = useQuery({ queryKey: ['products'], queryFn: () => api<Product[]>('/api/inventory/products/') })

  function search(value: string) {
    const next = new URLSearchParams(params) // copy, so the filter survives while typing
    if (value) next.set('q', value)
    else next.delete('q')
    setParams(next, { replace: true }) // replace: one Back press leaves the page, not every letter
  }

  const terms = query.toLowerCase().split(/\s+/).filter(Boolean)
  const rows = (products.data ?? [])
    .filter((p) => show === 'all' || (show === 'active') === p.is_active) // active, removed, or everything
    .filter((p) => { // every typed word must appear in the name or the product type
      const haystack = `${p.name} ${text.productTypes[p.product_type] ?? ''}`.toLowerCase()
      return terms.every((term) => haystack.includes(term))
    })
    .sort((a, b) => Number(!a.is_active) - Number(!b.is_active) || a.name.localeCompare(b.name)) // active first, then A to Z

  return (
    <div className="stack"> {/* the shell around this page already provides <main> */}
      <div className="row row-between">
        <h1>{text.productsTitle}</h1>
        {!adding && <button className="btn btn-primary" onClick={() => setAdding(true)}>{text.addProduct}</button>}
      </div>
      {adding && <ProductForm onDone={() => setAdding(false)} />}
      <nav className="tabs">
        <Link className="tab" to="/products" aria-current={show === 'active' ? 'page' : undefined}>{text.showActive}</Link>
        <Link className="tab" to="/products?show=removed" aria-current={show === 'removed' ? 'page' : undefined}>{text.showRemoved}</Link>
        <Link className="tab" to="/products?show=all" aria-current={show === 'all' ? 'page' : undefined}>{text.showAll}</Link>
      </nav>
      {products.isPending && <SkeletonList rows={3} />}
      {products.isError && <QueryError error={products.error} onRetry={() => void products.refetch()} />}
      {products.data?.length === 0 && !adding && (
        <EmptyState icon="package" title={text.noProducts} hint={text.emptyProductsHint}>
          <button className="btn btn-primary" onClick={() => setAdding(true)}>{text.addProduct}</button> {/* the next step, right where the emptiness is */}
        </EmptyState>
      )}
      {(products.data?.length ?? 0) > 0 && (
        <>
          <input className="input" type="search" autoComplete="off" aria-label={text.searchProducts}
            placeholder={text.searchProducts} value={query} onChange={(e) => search(e.target.value)} />
          <p className="muted" aria-live="polite">{rows.length} {rows.length === 1 ? text.productOne : text.productMany}</p>
        </>
      )}
      {rows.length === 0 && (products.data?.length ?? 0) > 0 && <p className="muted">{text.noProductMatches}</p>}
      <ul className="stack plain-list">
        {rows.map((product) => <ProductCard key={product.id} product={product} />)}
      </ul>
    </div>
  )
}