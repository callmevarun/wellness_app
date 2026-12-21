import { useSyncExternalStore } from 'react'

// useSyncExternalStore is React's way of reading something that lives outside React (here: the browser's connection status).
function subscribe(onChange: () => void) {
  window.addEventListener('online', onChange)
  window.addEventListener('offline', onChange)
  return () => {
    window.removeEventListener('online', onChange)
    window.removeEventListener('offline', onChange)
  }
}

// true while the browser believes it has a connection.
export function useOnline(): boolean {
  return useSyncExternalStore(subscribe, () => navigator.onLine !== false, () => true) // only an explicit false means offline
}