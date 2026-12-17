import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router' // useParams reads the :id from the address
import { api } from '../api/client'
import MealPlan from '../components/MealPlan.tsx'
import CustomerProducts from '../components/CustomerProducts.tsx'
import StaffNav from '../components/StaffNav.tsx'
import { text } from '../strings'

interface Person {
  email: string
  first_name: string
  last_name: string
  phone: string
  approval_status: string
}

export default function Customer() {
  const { id } = useParams() // string | undefined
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
          {p.approval_status === 'APPROVED'
            ? id && <><CustomerProducts customerId={id} /><MealPlan customerId={id} /></>
            : <p className="muted">{text.notApproved}</p>}
        </>
      )}
    </main>
  )
}