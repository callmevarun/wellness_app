import type { UseQueryResult } from '@tanstack/react-query' // the type of what a query hook returns
import { Link, useSearchParams } from 'react-router'
import { fullName } from '../api/customerQueries'
import type { CustomerRow } from '../api/customerQueries'
import { text } from '../strings'
import EmptyState from './EmptyState.tsx'
import QueryError from './QueryError.tsx'
import { SkeletonList } from './Skeleton.tsx'
import StatusChip from './StatusChip.tsx'

interface Props {
  list: UseQueryResult<CustomerRow[]> // which people to show (approved, inactive...), already fetched by the caller
  emptyText: string // what to say when the list is empty
  emptyHint?: string // and what to do about it
  showStatus?: boolean // true for lists that mix statuses, so each card carries its status chip
}

// A searchable list of customer cards. It replaces ApprovedList, so the same list works for every tab.
export default function CustomerList({ list, emptyText, emptyHint, showStatus = false }: Props) {
  const [params, setParams] = useSearchParams()
  const query = params.get('q') ?? '' // the search words live in the address, so Back from a profile keeps them

  function search(value: string) {
    const next = new URLSearchParams(params) // copy, so other parts of the address survive
    if (value) next.set('q', value)
    else next.delete('q')
    setParams(next, { replace: true }) // replace: typing doesn't fill the Back button with one entry per letter
  }

  const everyone = list.data ?? []
  const terms = query.toLowerCase().split(/\s+/).filter(Boolean) // "asha 98" becomes ["asha", "98"]
  const rows = everyone
    .map((c) => {
      const name = fullName(c) || c.email // email if no name
      // everything searchable in one lowercase string; the digits-only phone lets "98765" match "+91 98765 43210"
      const haystack = `${name} ${c.email} ${c.phone} ${c.phone.replace(/\D/g, '')}`.toLowerCase()
      return { c, name, haystack }
    })
    .filter((row) => terms.every((term) => row.haystack.includes(term))) // every word must match
    .sort((a, b) => a.name.localeCompare(b.name)) // A to Z; filter made a new array, so sorting it is safe

  const noun = everyone.length === 1 ? text.customerOne : text.customerMany
  const count = query ? `${rows.length} ${text.of} ${everyone.length} ${noun}` : `${everyone.length} ${noun}`

  return (
    <section className="stack">
      {list.isPending && <SkeletonList rows={4} avatar />}
      {list.isError && <QueryError error={list.error} onRetry={() => void list.refetch()} />}
      {list.data?.length === 0 && <EmptyState icon="users" title={emptyText} hint={emptyHint} />}
      {everyone.length > 0 && (
        <>
          <input className="input" type="search" autoComplete="off" aria-label={text.searchLabel}
            placeholder={text.searchPlaceholder} value={query} onChange={(e) => search(e.target.value)} />
          <p className="muted" aria-live="polite">{count}</p> {/* screen readers hear the count change as you type */}
        </>
      )}
      {everyone.length > 0 && rows.length === 0 && (
        <div className="stack">
          <p className="muted">{text.noMatches}</p>
          <button type="button" className="btn btn-secondary" onClick={() => search('')}>{text.clearSearch}</button>
        </div>
      )}
      <ul className="stack plain-list">
        {rows.map(({ c, name }) => ( // one card per customer
          <li key={c.id}>
            <Link className="card person" to={`/customers/${c.id}`}> {/* the whole card is tappable */}
              <span className="avatar" aria-hidden="true">{name.charAt(0).toUpperCase()}</span> {/* initial, hidden from screen readers */}
              <div>
                <div className="row"><strong>{name}</strong>{showStatus && <StatusChip status={c.approval_status} />}</div>
                <div className="muted">{c.email}</div>
                {c.phone && <div>{c.phone}</div>} {/* plain text: a link inside a link is invalid HTML */}
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}