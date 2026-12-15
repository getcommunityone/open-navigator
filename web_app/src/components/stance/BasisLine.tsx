import type { ReactNode } from 'react'
import { splitBasis } from '../../utils/basisLead'

/**
 * A story's basis line (owner, 2026-12-04: "I don't think most humans will read this wall of numbers"): the first
 * sentence under the title, and the rest of the counts, with anything passed as children (the recordings line), behind
 * "How we counted".
 */
export default function BasisLine({
  text,
  className,
  children,
  hideLead = false,
  foldLead = false,
  pending = false,
}: {
  text: string | null | undefined
  className: string
  children?: ReactNode
  /** #2493: the paragraph above already says the lead's count, so the lead is not said again. */
  hideLead?: boolean
  /** #3179: the counts beside it already say the lead's count, so the lead moves behind "How we counted" (not dropped). */
  foldLead?: boolean
  /** #3687: the counts are still loading. One empty line is held and nothing is claimed ("Not enough recorded meetings…"). */
  pending?: boolean
}) {
  if (pending) return <p className={className} aria-hidden="true">{'\u00a0'}</p>
  const { lead: first, rest: more } = splitBasis(text)
  const lead = hideLead || foldLead ? '' : first
  const rest = foldLead && !hideLead ? [first, more].filter(Boolean).join(' ') : more
  // As before #3179: with no lead shown and nothing passed in, there is no line; a folded lead still has its disclosure.
  const folded = foldLead && !hideLead && Boolean(first)
  if (!lead && !folded && !children) return null
  return (
    <>
      {lead && <p className={className}>{lead}</p>}
      {(rest || children) && (
        <details className="story-basis-more">
          <summary>How we counted</summary>
          {rest && <p className={className}>{rest}</p>}
          {children}
        </details>
      )}
    </>
  )
}
