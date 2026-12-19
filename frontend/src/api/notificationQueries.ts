import { useQuery } from '@tanstack/react-query'
import { api } from './client'

// How many alerts are unread. Both the sidebar link and the phone's top-bar bell use this one question,
// so the server is asked once and both show the same number.
export function useUnreadCount() {
  return useQuery({
    queryKey: ['unread-count'],
    queryFn: () => api<{ unread: number }>('/api/notifications/unread-count/'),
    refetchInterval: 60_000, // ask again every minute, so a new alert appears without a refresh
  })
}