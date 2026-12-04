import { sourceLinkText } from '../../utils/siteTimeline'

interface Props {
  /** The source's name as served; the line leaves "Source:" out when there is none. */
  name: string | null | undefined
  url: string | null | undefined
  /** The element to draw: a paragraph in a record, a span under a list row. */
  as?: 'p' | 'span'
  className?: string
  /** Hosts never linked; defaults to `NO_LINK_HOSTS` (a test seam). */
  noLink?: ReadonlySet<string>
}

/**
 * The one source line a site's record carries, on the Over time map and on the Sites squares (#1699, #1700):
 * "Source: Epoch AI · Open on epoch.ai ↗". The name is plain text, never the link. The link says where it leaves to and
 * opens a new tab; it is left out when the URL has no usable host or the host is one a record never links to. A line
 * with neither a name nor a link is not drawn.
 */
export default function SourceLine({ name, url, as: Tag = 'p', className = 'dc-tl-card-meta', noLink }: Props) {
  const text = sourceLinkText(url, noLink)
  if (!name && !text) return null
  return (
    <Tag className={className}>
      {name ? `Source: ${name}` : null}
      {text && url && (
        <>
          {name ? ' · ' : null}
          <a href={url} target="_blank" rel="noopener noreferrer">
            {text}
          </a>
        </>
      )}
    </Tag>
  )
}
