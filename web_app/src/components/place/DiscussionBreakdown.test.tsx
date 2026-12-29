// A town's decisions and votes in short. Every count here is a test stand-in: none of this is served.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import DiscussionBreakdown from './DiscussionBreakdown'

const ID = 'testville_0100001'
function draw(votes: { yesVotes: number; noVotes: number }) {
  const client = new QueryClient()
  client.setQueryData(['town', 'discussion-breakdown', ID], {
    topics: [{ label: 'Housing', count: 2, pct: 100 }],
    totalDecisions: 2,
    meetingsRead: 1,
    approvedCount: 2,
    deniedCount: 0,
    heldCount: 0,
    otherCount: 0,
    ...votes,
  })
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <DiscussionBreakdown jurisdictionId={ID} placeName="Testville" />
    </QueryClientProvider>,
  )
}

describe('the votes in short', () => {
  it('says when no vote count is on record, with no zeros and no bar (#5552)', () => {
    const html = draw({ yesVotes: 0, noVotes: 0 })
    expect(html).toContain('No vote counts on record for these decisions.')
    expect(html).not.toContain('0 yes')
    expect(html).not.toContain('NaN')
  })

  it('counts the votes on record, a side with none included', () => {
    const html = draw({ yesVotes: 9, noVotes: 0 })
    expect(html).toContain('9 yes')
    expect(html).toContain('0 no')
    expect(html).toContain('width:100%')
    expect(html).not.toContain('No vote counts on record')
  })
})
