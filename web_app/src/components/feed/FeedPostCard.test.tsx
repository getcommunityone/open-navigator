// @vitest-environment node
// Follow for the card's town, in the row with the vote and Save (#5479). Every record here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import type { FeedPost } from './posts'

vi.mock('../MeetingThumbnail', () => ({ default: () => <img data-testid="picture" alt="" /> }))
// The site's own Follow button, drawn as its props: what it asks the server is its own test's business.
vi.mock('../FollowTargetButton', () => ({
  default: (p: Record<string, unknown>) => (
    <button
      type="button"
      data-testid="follow"
      data-target={`${p.targetType}:${p.targetId}`}
      data-following={String(p.following)}
      data-count={String(p.showCount)}
      data-email={String(p.emailSwitch)}
      data-in-row={String(p.inRow)}
    >
      {String(p.label)}
    </button>
  ),
}))

import FeedPostCard from './FeedPostCard'

const post: FeedPost = {
  key: 'm5', date: '2026-01-02', place: 'Testville, AL', body: 'City Council', headline: 'Test decision', summary: null, excerpt: null,
  excerptLabel: null, outcome: 'Approved 4–1', note: null, videoId: 'abcdefghijk', startSeconds: null, meetingUrl: '/meetings/5',
  decisionUrl: '/decisions/d1', decisionId: 'd1', placeId: 'testville_0100001', townName: 'Testville', stateCode: 'AL',
}
const draw = (p: FeedPost, followed?: ReadonlySet<string>) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <FeedPostCard post={p} followed={followed} />
    </MemoryRouter>,
  )

describe('a Home card whose record names its town', () => {
  it('shows the vote, Save and Follow for the town, in that order, above the picture', () => {
    const html = draw(post)
    const at = (s: string) => html.indexOf(s)
    expect(at('data-testid="card-row"')).toBeGreaterThan(-1)
    expect(at('Approved 4–1')).toBeGreaterThan(at('data-testid="card-row"'))
    expect(at('Approved 4–1')).toBeLessThan(at('aria-label="Save: Test decision"'))
    expect(at('aria-label="Save: Test decision"')).toBeLessThan(at('data-testid="follow"'))
    expect(at('data-testid="follow"')).toBeLessThan(at('data-testid="picture"'))
    expect(html).toContain('>Follow Testville<')
  })

  it('follows the record’s own place, with no count, and leaves the email line on: following turns the weekly email on', () => {
    const html = draw(post)
    expect(html).toContain('data-target="place:testville_0100001"')
    expect(html).toContain('data-following="false"')
    expect(html).toContain('data-count="false"')
    // The button's own line says so before the click; a card never turns it off.
    expect(html).not.toContain('data-email="false"')
  })

  it('puts the button’s parts in the card’s own row, so the sign-in prompt opens under the buttons and none moves', () => {
    const html = draw(post)
    expect(html).toContain('data-in-row="true"')
    expect(html).toContain('<span class="contents" data-testid="card-follow">')
    // Save and Follow are items of the row itself, not of a group the prompt would widen.
    const row = html.slice(html.indexOf('data-testid="card-row"'))
    expect(row.indexOf('aria-label="Save: Test decision"')).toBeLessThan(row.indexOf('data-testid="card-follow"'))
    expect(html).toMatch(/<div class="[^"]*flex-wrap[^"]*justify-end[^"]*" data-testid="card-row"><span class="mr-auto /)
  })

  it('knows a town the reader already follows from the page’s own list', () => {
    expect(draw(post, new Set(['testville_0100001']))).toContain('data-following="true"')
    expect(draw(post, new Set(['otherville_0100002']))).toContain('data-following="false"')
  })
})

describe('a Home card whose record names no town id', () => {
  it('has no Follow, and keeps the vote and Save', () => {
    const html = draw({ ...post, placeId: null, townName: null })
    expect(html).not.toContain('data-testid="follow"')
    expect(html).toContain('Approved 4–1')
    expect(html).toContain('aria-label="Save: Test decision"')
  })

  it('shows Follow alone on a card with a town but no decision', () => {
    const html = draw({ ...post, outcome: null, decisionUrl: null, decisionId: null })
    expect(html).toContain('data-testid="follow"')
    expect(html).not.toContain('data-testid="save-decision"')
  })

  it('has no row at all with no vote, no decision and no town', () => {
    expect(draw({ ...post, outcome: null, decisionUrl: null, decisionId: null, placeId: null, townName: null })).not.toContain('data-testid="card-row"')
  })
})
