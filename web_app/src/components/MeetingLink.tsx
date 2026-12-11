import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { internalMeetingUrl } from '../lib/meetingHref'

/** A meeting link opens our meeting page (#3075); a URL that is not a meeting keeps its own off-site link. */
export default function MeetingLink({ url, className, children }: { url: string; className?: string; children: ReactNode }) {
  const to = internalMeetingUrl(url)
  if (to) return <Link to={to} className={className}>{children}</Link>
  return (
    <a href={url} target="_blank" rel="noopener noreferrer" className={className}>
      {children}
    </a>
  )
}
