import { useQuery } from '@tanstack/react-query'
import { Link, useParams, useSearchParams } from 'react-router' // the address holds the id and which tab is open
import { api } from '../api/client'
import BodyAndGoal from '../components/BodyAndGoal.tsx'
import CustomerProducts from '../components/CustomerProducts.tsx'
import MealCorrect from '../components/MealCorrect.tsx'
import MealPlan from '../components/MealPlan.tsx'
import StaffNav from '../components/StaffNav.tsx'
import { text } from '../strings'

interface Person {
  email: string
  first_name: string
  last_name: string
  phone: string
  approval_status: string
}

const TABS = ['weight', 'products', 'meals'] as const

export default function Customer() {
  const { id } = useParams() // string | undefined
  const [params] = useSearchParams()
  const asked = params.get('tab')
  const tab = TABS.find((t) => t === asked) ?? 'weight' // anything unknown opens the first tab
  const person = useQuery({
    queryKey: ['customer', id],
    queryFn: () => api<Person>(`/api/customers/${id}/`),
    enabled: id !== undefined, // don't ask until we have an id
  })
  const p = person.data

  return (
    <main className="page stack">
      <StaffNav />
      <Link to="/?tab=approved">{text.backToCustomers}</Link>
      {person.isPending && <p className="muted">{text.loading}</p>}
      {person.isError && <p className="error" role="alert">{person.error.message}</p>}
      {p && (
        <>
          <h1>{`${p.first_name} ${p.last_name}`.trim() || p.email}</h1>
          <div>{p.email}</div>
          {p.phone && <a href={`tel:${p.phone}`}>{p.phone}</a>}
          {p.approval_status === 'APPROVED' && id ? (
            <>
              <nav className="tabs">
                {TABS.map((t) => (
                  <Link key={t} className="tab" to={`/customers/${id}?tab=${t}`} aria-current={tab === t ? 'page' : undefined}>
                    {text.customerTabs[t]}
                  </Link>
                ))}
              </nav>
              {tab === 'weight' && <BodyAndGoal customerId={id} />}
              {tab === 'products' && <CustomerProducts customerId={id} />}
              {tab === 'meals' && <><MealPlan customerId={id} /><MealCorrect customerId={id} /></>}
            </>
          ) : (
            <p className="muted">{text.notApproved}</p>
          )}
        </>
      )}
    </main>
  )
}