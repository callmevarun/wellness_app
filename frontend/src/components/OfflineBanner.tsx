import { useOnline } from '../hooks/useOnline'
import { text } from '../strings'
import Icon from './Icon.tsx'

// A bar that appears only while the connection is lost, and disappears by itself when it returns.
export default function OfflineBanner() {
  const online = useOnline()
  if (online) return null
  return (
    <div className="offline-banner" role="status"> {/* announced politely when it appears */}
      <Icon name="wifi-off" size={18} />
      <span>{text.offlineBanner}</span>
    </div>
  )
}