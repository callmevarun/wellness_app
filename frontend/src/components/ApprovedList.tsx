import { useQuery } from '@tanstack/react-query' // fetches and caches server data
import { Link } from 'react-router'
import { api } from '../api/client'
import { text } from '../strings'

interface Customer { // the fields we show
  id: string
  email: string
  first_name: string
  last_name: string
  phone: string
}

export default function ApprovedList() {
  const approved = useQuery({
    queryKey: ['approved-customers'], // its own cache entry, separate from pending
    queryFn: () => api<Customer[]>('/api/customers/?status=APPROVED'), // Django filters
  })

  return (
    <section className="stack">
      <h2>{text.approvedTitle}</h2>
      {approved.isPending && <p className="muted">{text.loading}</p>}
      {approved.isError && <p className="error" role="alert">{approved.error.message}</p>}
      {approved.data?.length === 0 && <p className="muted">{text.approvedEmpty}</p>}
      <ul className="stack plain-list">
        {approved.data?.map((c) => { // one card per customer
          const name = `${c.first_name} ${c.last_name}`.trim() || c.email // email if no name
          return (
            <li key={c.id}>
              <Link className="card person" to={`/customers/${c.id}`}> {/* the whole card is tappable */}
              <span className="avatar" aria-hidden="true">{name.charAt(0).toUpperCase()}</span> {/* initial, hidden from screen readers */}
              <div>
                <strong>{name}</strong>
                <div className="muted">{c.email}</div>
                {c.phone && <div>{c.phone}</div>} {/* plain text: a link inside a link is invalid HTML */}
              </div>
              </Link>
            </li>
          )
        })}
      </ul>
    </section>
  )
}