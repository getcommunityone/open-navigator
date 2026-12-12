import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import TopicPositionsBreakdown from './TopicPositionsBreakdown'
import { GENERIC_POSITIONS, SPLIT_NOTE } from '../../utils/topicPositions'

describe('TopicPositionsBreakdown allSides wording (#2085)', () => {
  const counts = { meetings: 8581, read: 8581, for: 172, against: 138, split: 33, silent: 8238 }

  it('uses combined-group bar labels and split note when allSides is true', () => {
    const html = renderToStaticMarkup(
      <TopicPositionsBreakdown counts={counts} words={GENERIC_POSITIONS} scopeLabel="National" allSides />,
    )
    expect(html).toContain('Mostly supported')
    expect(html).toContain('Mostly opposed')
    expect(html).toContain('Neither took a side')
    expect(html).toContain('the public or officials took both sides, or disagreed with each other')
    expect(html).not.toContain('Public mostly')
    expect(html).not.toContain("Public didn't speak on it")
    expect(html).not.toContain('the public spoke on both sides')
  })

  it('keeps public-only labels and SPLIT_NOTE unchanged when allSides is false', () => {
    const html = renderToStaticMarkup(
      <TopicPositionsBreakdown counts={counts} words={GENERIC_POSITIONS} scopeLabel="National" />,
    )
    expect(html).toContain('Public mostly supported')
    expect(html).toContain('Public mostly opposed')
    expect(html).toContain("Public didn&#x27;t speak on it")
    expect(html).toContain(SPLIT_NOTE)
  })
})

describe('TopicPositionsBreakdown council wording (#2161)', () => {
  const counts = { meetings: 40, read: 40, for: 10, against: 20, split: 4, silent: 6 }
  it('names voting officials, not the public, under Compare: Officials', () => {
    const html = renderToStaticMarkup(
      <TopicPositionsBreakdown counts={counts} words={GENERIC_POSITIONS} scopeLabel="Alabama" who="council" />,
    )
    expect(html).toContain('Mostly opposed')
    expect(html).toContain('No official took a side')
    expect(html).toContain('voting officials took both sides, or disagreed with each other')
    expect(html).not.toMatch(/public/i)
  })
  it('names voting officials in the empty state', () => {
    const none = { meetings: 0, read: 0, for: 0, against: 0, split: 0, silent: 0 }
    const html = renderToStaticMarkup(
      <TopicPositionsBreakdown counts={none} words={GENERIC_POSITIONS} scopeLabel="Alabama" who="council" />,
    )
    expect(html).toContain('voting officials&#x27; position')
  })
})
