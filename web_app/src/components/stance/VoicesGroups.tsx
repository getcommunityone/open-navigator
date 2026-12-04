import type { ReactNode } from 'react'
import type { Stance } from '../../utils/boxSplit'
import { SideColumn, type Passage } from './SidesBlock'

export interface VoiceSide {
  title: string
  side: Stance
  items: Passage[]
}

/** The sentence under "Officials" (#1675): the API serves no official's own words for the story, only counts of meetings. */
export const OFFICIALS_NOT_ON_RECORD = "Officials' own statements are not on record for this story."

/**
 * "Who spoke up", as two labelled groups (#1675): the public's own words, then officials. Each quote is the one speaker card.
 * A side with no quote is left out; with none at all the public group is left out too.
 */
export function PublicGroup({ sides }: { sides: VoiceSide[] }) {
  if (sides.length === 0) return null
  return (
    <section className="stance-voices-group" data-testid="voices-public" aria-label="The public">
      <h3 className="stance-voices-group-title">The public</h3>
      <div className="stance-sides stance-voices-quotes" data-testid="positions-quotes" data-lenis-prevent>
        {sides.map((s) => (
          <SideColumn key={s.title} title={s.title} items={s.items} side={s.side} />
        ))}
      </div>
    </section>
  )
}

/**
 * Officials: the counts the screen already shows (`children`, from the served meeting counts; a count that is zero or missing
 * is left out there), and one plain sentence that their own statements are not on record. Nothing is filled in.
 */
export function OfficialsGroup({ children }: { children?: ReactNode }) {
  return (
    <section className="stance-voices-group" data-testid="voices-officials" aria-label="Officials">
      <h3 className="stance-voices-group-title">Officials</h3>
      {children}
      <p className="stance-note" data-testid="officials-not-on-record">
        {OFFICIALS_NOT_ON_RECORD}
      </p>
    </section>
  )
}
