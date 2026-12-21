import { QueryClient } from '@tanstack/react-query'
import { ApiError } from './api/client'

// Retry only when trying again can actually help: a dropped connection or a server hiccup, and then only once.
// "Not allowed", "not found" or "invalid" (4xx) are answers, not accidents, so retrying them just wastes seconds.
function worthRetrying(failureCount: number, error: Error): boolean {
  if (error instanceof ApiError && error.status >= 400 && error.status < 500) return false
  return failureCount < 1
}

// Keeps a copy of every answer from the server so screens share data and don't ask twice.
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: worthRetrying,
      retryDelay: 1000, // one second, not the library's growing wait
      networkMode: 'always', // try even when the browser says "offline", so a person gets a clear error right away
    },
    mutations: {
      networkMode: 'always', // a save made offline fails at once with a message; it is never queued up and sent later by surprise
    },
  },
})