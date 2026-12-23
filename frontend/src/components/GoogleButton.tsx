import { useEffect, useRef, useState } from 'react' // run code after drawing, keep a DOM node, keep a flag
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api, refreshCsrf } from '../api/client'
import { text } from '../strings'
import { FormErrors } from './Field.tsx'

// Only the parts of Google's script that we use, so TypeScript can check our calls
type GoogleId = {
  initialize: (options: { client_id: string; callback: (reply: { credential: string }) => void }) => void
  renderButton: (holder: HTMLElement, options: Record<string, string | number>) => void
}
declare global { // tells TypeScript that window.google may exist
  interface Window { google?: { accounts: { id: GoogleId } } }
}

let loading: Promise<void> | null = null // shared, so the script is added only once

function loadGoogle() {
  if (window.google) return Promise.resolve() // already there
  loading ??= new Promise<void>((resolve, reject) => { // ??= creates it only if there is none yet
    const script = document.createElement('script')
    script.src = 'https://accounts.google.com/gsi/client'
    script.async = true // don't block the page
    script.onload = () => resolve()
    script.onerror = () => { // offline or blocked
      loading = null // allow another try on the next visit
      script.remove()
      reject(new Error('Google script failed'))
    }
    document.head.appendChild(script) // adding the tag starts the download
  })
  return loading
}

export default function GoogleButton() {
  const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID // public id; empty means the feature is off
  const queryClient = useQueryClient()
  const holder = useRef<HTMLDivElement>(null) // the empty box Google draws into
  const [ready, setReady] = useState(false) // true once the button is drawn

  const signIn = useMutation({
    mutationFn: (credential: string) => api('/api/auth/google/', { method: 'POST', body: { credential } }),
    onSuccess: async () => { // same steps as the password login
      await refreshCsrf()
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' })
      await queryClient.resetQueries({ queryKey: ['me'] })
    },
  })
  const { mutate } = signIn // this function never changes, so the effect below runs once

  useEffect(() => {
    if (!clientId) return
    let gone = false // set when the page is left before the script arrives
    loadGoogle().then(() => {
      if (gone || !window.google || !holder.current) return
      window.google.accounts.id.initialize({ client_id: clientId, callback: ({ credential }) => mutate(credential) })
      window.google.accounts.id.renderButton(holder.current, {
        type: 'standard', theme: 'outline', size: 'large', text: 'continue_with', shape: 'pill',
        width: Math.min(400, Math.max(200, window.innerWidth - 64)), // Google accepts 200 to 400
      })
      setReady(true)
    }).catch(() => {}) // stay hidden: the password form still works
    return () => { gone = true } // cleanup
  }, [clientId, mutate])

  if (!clientId) return null // draw nothing at all
  return (
    <div className={ready ? 'stack' : 'google-waiting'}> {/* collapsed until Google has drawn */}
      <div className="divider">{text.orWord}</div>
      <div className="google-holder" ref={holder} />
      {signIn.isPending && <p role="status">{text.signingIn}</p>}
      <FormErrors error={signIn.error} shown={[]} /> {/* shows the server's refusal message */}
    </div>
  )
}