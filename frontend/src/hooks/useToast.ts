import { createContext, useContext } from 'react'

export type ShowToast = (message: string) => void

// Without a ToastProvider around the app (for example in a test), showing a toast simply does nothing.
export const ToastContext = createContext<ShowToast>(() => {})

// Usage inside a component: const toast = useToast(), then toast('Weight saved') after a successful save.
export function useToast(): ShowToast {
  return useContext(ToastContext)
}