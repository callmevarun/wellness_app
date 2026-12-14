import { Link } from 'react-router'
import { text } from '../strings'

export default function NotFound() {
  return (
    <main className="page stack">
      <h1>{text.notFoundTitle}</h1>
      <p>{text.notFoundBody}</p>
      <Link to="/">{text.goHome}</Link>
    </main>
  )
}
