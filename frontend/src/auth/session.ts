import { useQuery } from '@tanstack/react-query' // fetches and caches server data
import { api, ApiError } from '../api/client' // our one request function

export interface Me { // the shape /api/auth/me/ returns
  email: string
  role: 'STAFF' | 'CUSTOMER' | 'TECH_ADMIN'
  access_state: string // a plain string, so an unknown state still lands on the status screen
}

async function fetchMe(): Promise<Me | null> { // null means "not logged in"
  try {
    return await api<Me>('/api/auth/me/') // await inside try, so the catch can see failures
  } catch (error) {
    if (error instanceof ApiError && error.status === 403) return null // Django's answer to a visitor
    throw error // offline or server error is NOT the same as logged out
  }
}

export function useMe() { // every screen asks this; the cache makes it one shared answer
  return useQuery({ queryKey: ['me'], queryFn: fetchMe, retry: false })
}

export function pathFor(me: Me | null): string { // the single rule for where someone belongs
  if (me === null) return '/login'
  if (me.access_state === 'MFA_REQUIRED') return '/mfa'
  if (me.access_state === 'OK') return '/'
  return '/status' // everything else fails closed
}