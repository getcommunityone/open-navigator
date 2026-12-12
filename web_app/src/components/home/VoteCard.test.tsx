import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import VoteCard from './VoteCard'
import type { VoteEvidence } from './compareLayers'

const vote = (o: Partial<VoteEvidence> = {}): VoteEvidence => ({
  video_id: 'openpublica:x',
  item: 'Suspension hearing',
  outcome: 'Passed',
  tally: 'Tally not recorded',
  opposed: null,
  source_href: null,
  movers: null,
  jurisdiction_name: null,
  start_seconds: null,
  meeting_href: null,
  ...o,
})

const html = (v: VoteEvidence, place = '') => renderToStaticMarkup(<VoteCard place={place} vote={v} />)

describe('VoteCard (#3285)', () => {
  it('shows the tally and who voted no, linking the source', () => {
    const h = html(vote({ tally: '8 yes, 1 no', opposed: 'Councilor Williams', source_href: 'https://example.org/m' }), 'Birmingham, AL')
    expect(h).toContain('8 yes, 1 no')
    expect(h).toContain('Voted no: Councilor Williams')
    expect(h).toContain('href="https://example.org/m"')
  })
  it('says the tally was not recorded and invents none', () => {
    const h = html(vote())
    expect(h).toContain('Tally not recorded')
    expect(h).not.toContain('Voted no')
  })
  it('shows names even with no tally', () => {
    const h = html(vote({ opposed: 'Mr. Lee' }))
    expect(h).toContain('Tally not recorded')
    expect(h).toContain('Voted no: Mr. Lee')
  })
})
