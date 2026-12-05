import type { ReactNode } from 'react'
import { splitBasis } from '../../utils/basisLead'

/**
 * A story's basis line (owner, 2026-12-04: "I don't think most humans will read this wall of numbers"): the first
 * sentence under the title, and the rest of the counts, with anything passed as children (the recordings line), behind
 * "How we counted".
 */
export default function BasisLine({ text, className, children }: { text: string | null | undefined; className: string; children?: ReactNode }) {
  const { lead, rest } = splitBasis(text)
  if (!lead && !children) return null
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
