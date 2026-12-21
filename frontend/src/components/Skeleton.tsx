import { text } from '../strings'

// A grey bar that shimmers while real content is on its way. aria-hidden: it carries no information.
export function Skeleton({ width = '100%', height = '1rem', circle = false }: { width?: string; height?: string; circle?: boolean }) {
  return <span className={circle ? 'skeleton skeleton-circle' : 'skeleton'} style={{ width, height }} aria-hidden="true" />
}

interface ListProps {
  rows?: number // how many placeholder cards
  avatar?: boolean // true for people (a circle and two lines), false for plain cards (a title and three lines)
}

// Placeholder cards shaped like the real list, so the page does not jump when the data arrives.
export function SkeletonList({ rows = 3, avatar = false }: ListProps) {
  return (
    <div role="status"> {/* a screen reader hears "Loading…" once; the grey shapes are silent */}
      <span className="sr-only">{text.loading}</span>
      <ul className="stack plain-list" aria-hidden="true">
        {Array.from({ length: rows }, (_, i) => (
          <li key={i} className={avatar ? 'card person' : 'card'}>
            {avatar && <Skeleton circle width="2.875rem" height="2.875rem" />}
            <div className="skeleton-lines">
              <Skeleton width="55%" height="1.1rem" />
              <Skeleton width="85%" height="0.9rem" />
              {!avatar && <Skeleton width="70%" height="0.9rem" />}
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}