import { useQuery } from '@tanstack/react-query' // fetches and caches server data
import { api } from './client' // our one request function

// One place that knows how to ask the server for the two customer lists, so the tabs, the banner and the lists
// all share the same cached answer instead of each asking again.

export interface CustomerRow { // the fields the lists show
  id: string
  email: string
  first_name: string
  last_name: string
  phone: string
  approval_status: string // PENDING, APPROVED, REJECTED or SUSPENDED
}

export interface PendingCustomer extends CustomerRow { // a pending person also says whether they can be approved yet
  email_verified: boolean
  details_complete: boolean
}

export const APPROVED_KEY = ['approved-customers'] as const // the cache labels. "as const" keeps them exact
export const PENDING_KEY = ['pending-customers'] as const
export const INACTIVE_KEY = ['inactive-customers'] as const // suspended and rejected accounts

export function useApprovedCustomers() {
  return useQuery({ queryKey: APPROVED_KEY, queryFn: () => api<CustomerRow[]>('/api/customers/?status=APPROVED') }) // Django filters
}

export function usePendingCustomers() {
  return useQuery({ queryKey: PENDING_KEY, queryFn: () => api<PendingCustomer[]>('/api/customers/?status=PENDING') })
}

export function useInactiveCustomers(enabled: boolean) { // enabled: only ask the server while the Inactive tab is open
  return useQuery({
    queryKey: INACTIVE_KEY,
    queryFn: () => api<CustomerRow[]>('/api/customers/'), // no filter: the server takes one status at a time, so we ask for all...
    select: (rows) => rows.filter((r) => r.approval_status === 'SUSPENDED' || r.approval_status === 'REJECTED'), // ...and keep these two
    enabled,
  })
}

export function fullName(c: CustomerRow): string { // "" when the person has not entered a name yet
  return `${c.first_name} ${c.last_name}`.trim()
}