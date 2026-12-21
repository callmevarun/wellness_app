import { describeError } from '../api/errors'
import { text } from '../strings'
import Icon from './Icon.tsx'

interface Props {
  error: Error // what useQuery reports in "error"
  onRetry?: () => void // pass the query's refetch so a "Try again" button appears
}

// A failed load, in plain words, with a way to try again.
export default function QueryError({ error, onRetry }: Props) {
  const { title, hint } = describeError(error)
  return (
    <div className="error-block card" role="alert">
      <span className="alert-icon alert-icon-danger"><Icon name="triangle-alert" size={20} /></span>
      <div className="alert-body">
        <strong>{title}</strong>
        <p className="muted">{hint}</p>
      </div>
      {onRetry && <button className="btn btn-secondary" onClick={onRetry}>{text.tryAgain}</button>}
    </div>
  )
}