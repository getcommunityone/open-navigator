import type { ReactNode, RefObject } from 'react'
import SourceLine from './SourceLine'
import type { CardCorner } from './countyCardCorner'
import './RecordOverlay.css'

/** One site's record, or a list of the sites a tap landed on to choose from (#1699, #1700). */
export type OverlayContent =
  | { kind: 'record'; name: string; lines: string[]; source: { name: string | null; url: string | null } | null }
  | { kind: 'choices'; heading: string; rows: { id: string; name: string; note: string | null }[] }

interface Props {
  content: OverlayContent
  corner: CardCorner
  /** Takes focus when the overlay opens, so a screen reader starts at the heading. */
  headRef: RefObject<HTMLElement | null>
  onClose: () => void
  onChoose: (id: string) => void
  /** Extra content after the record's lines, before its source line. */
  children?: ReactNode
}

/**
 * The record card and the "N sites here" chooser, shared by the Over time map and the Sites squares. Its placement is
 * the caller's box (the nearest positioned ancestor) in the corner the caller picked; on a phone it covers that box's
 * figure at reading size (RecordOverlay.css). Escape inside it closes it, and `data-keeps-escape` keeps the story's own
 * Escape from closing the story underneath.
 */
export default function RecordOverlay({ content, corner, headRef, onClose, onChoose, children }: Props) {
  const head = headRef as RefObject<HTMLParagraphElement>
  return (
    <div
      className="dc-tl-card-wrap"
      data-keeps-escape=""
      data-h={corner.h}
      data-v={corner.v}
      onKeyDown={(e) => {
        if (e.key === 'Escape') {
          e.stopPropagation()
          onClose()
        }
      }}
    >
      <div className="dc-tl-card" role="dialog" aria-label={content.kind === 'record' ? content.name : content.heading}>
        <button type="button" className="dc-tl-card-close" onClick={onClose} aria-label="Close">
          ×
        </button>
        <p className="dc-tl-card-name" tabIndex={-1} ref={head}>
          {content.kind === 'record' ? content.name : content.heading}
        </p>
        {content.kind === 'record' ? (
          <>
            {content.lines.filter(Boolean).map((l) => (
              <p key={l} className="dc-tl-card-meta">
                {l}
              </p>
            ))}
            {children}
            {content.source && <SourceLine name={content.source.name} url={content.source.url} />}
          </>
        ) : (
          <ul className="dc-tl-choices">
            {content.rows.map((c) => (
              <li key={c.id}>
                <button type="button" className="dc-tl-choice" onClick={() => onChoose(c.id)}>
                  <span className="dc-tl-choice-name">{c.name}</span>
                  {c.note && <span className="dc-tl-card-meta"> · {c.note}</span>}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
