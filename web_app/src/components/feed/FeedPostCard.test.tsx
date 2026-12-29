// @vitest-environment node
// A meeting in Home's feed (#5479, #5532). Every record here is a test stand-in.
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

import FeedPostCard, { watchLabel } from './FeedPostCard'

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
  it('shows the headline, the place and the outcome with its vote on the picture, then Details, Save, Share and Follow', () => {
    const html = draw(post)
    const marks = ['data-testid="card-picture"', 'data-testid="picture"', 'Test decision</a></h3>', 'Testville, AL · City Council', 'Approved 4–1', 'data-testid="card-row"', '>Details<', 'aria-label="Save: Test decision"', '>Share<', 'data-testid="follow"']
    const at = marks.map((m) => html.indexOf(m))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
    expect(html.split('Approved 4–1')).toHaveLength(2)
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

  it('gives Follow a line of its own on a narrow card, so its email line and sign-in prompt move no other button', () => {
    const html = draw(post)
    expect(html).toContain('data-in-row="true"')
    const row = html.slice(html.indexOf('data-testid="card-row"'))
    expect(row.indexOf('aria-label="Save: Test decision"')).toBeLessThan(row.indexOf('data-testid="card-follow"'))
    expect(html).toMatch(/<span class="[^"]*max-\[639px\]:w-full[^"]*" data-testid="card-follow">/)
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

})

describe('what a card opens (#4912)', () => {
  const href = (html: string, name: RegExp) => [...html.matchAll(/<a ([^>]*)>/g)].map((m) => m[1]).filter((a) => name.test(a)).map((a) => /href="([^"]+)"/.exec(a)![1])

  it('is our own meeting page, in the same tab, from the headline and the white button', () => {
    const html = draw({ ...post, startSeconds: 90, meetingUrl: '/meetings/5?t=90' })
    expect(html).toMatch(/<h3[^>]*><a [^>]*href="\/meetings\/5\?t=90"/)
    expect(href(html, /aria-label="Watch at 1:30: Test decision"/)).toEqual(['/meetings/5?t=90'])
    expect(html).not.toContain('target="_blank"')
  })

  it('opens from anywhere on the picture: the link’s hit area is measured from the whole box, and the button is over it', () => {
    const html = draw(post)
    expect(html).toMatch(/<h3[^>]*><a [^>]*class="[^"]*after:absolute after:inset-0[^"]*"/)
    const box = /<div class="([^"]*)" data-testid="card-picture"/.exec(html)![1].split(' ')
    const words = /<div class="([^"]*)" data-testid="card-words"/.exec(html)![1].split(' ')
    expect(box).toContain('relative')
    // A positioned box of words would take the hit area for itself, and most of the picture would do nothing.
    expect(words).not.toContain('relative')
    expect(words).toContain('z-[1]')
    expect(html).toMatch(/<a [^>]*class="relative [^"]*"[^>]*aria-label="Watch meeting: Test decision"|<a [^>]*aria-label="Watch meeting: Test decision"[^>]*class="relative /)
  })

  it('a meeting we hold no page for has a plain headline, and a separate link that says it is the source', () => {
    const html = draw({ ...post, meetingUrl: 'https://example.org/agenda', decisionUrl: null, decisionId: null })
    expect(html).toMatch(/<h3[^>]*>Test decision<\/h3>/)
    expect(html).toMatch(/<a [^>]*href="https:\/\/example.org\/agenda"[^>]*target="_blank"|<a [^>]*target="_blank"[^>]*href="https:\/\/example.org\/agenda"/)
    expect(html).toContain('aria-label="View the source: Test decision"')
    expect(html).toContain('aria-label="Share: Test decision"')
  })

  it('the headline opens our decision page when only the meeting is on the source’s site', () => {
    expect(draw({ ...post, meetingUrl: 'https://example.org/agenda' })).toMatch(/<h3[^>]*><a [^>]*href="\/decisions\/d1"/)
  })

  it('says what the button does: watch only when there is a recording, at a moment only when we know it', () => {
    expect(watchLabel({ startSeconds: null, meetingUrl: '/meetings/5' }, true)).toBe('Watch meeting')
    expect(watchLabel({ startSeconds: 462, meetingUrl: '/meetings/5' }, true)).toBe('Watch at 7:42')
    expect(watchLabel({ startSeconds: null, meetingUrl: '/meetings/5' }, false)).toBe('Open meeting')
    expect(watchLabel({ startSeconds: 462, meetingUrl: 'https://example.org/agenda' }, true)).toBe('View the source')
  })
})

describe('what a card says about itself', () => {
  it('shows why it is here without a press: the passage of a followed topic, or the lens’s note', () => {
    const html = draw({ ...post, excerpt: 'the <mark>data center</mark> vote', excerptLabel: 'Data centers', note: 'A test note' })
    expect(html).toContain('Mentions · Data centers')
    expect(html).toContain('<mark')
    expect(html).toContain('A test note')
  })

  it('keeps the AI summary behind a button that says it is closed', () => {
    const html = draw({ ...post, summary: 'A test summary.' })
    expect(html).toMatch(/<button [^>]*aria-expanded="false"[^>]*aria-label="Summary: Test decision"/)
    expect(html).not.toContain('A test summary.')
    expect(draw(post)).not.toContain('aria-expanded')
  })

  it('has no picture box to fill when the meeting has no recording we can show: the same card, plain', () => {
    for (const videoId of [null, 'facebook:123']) {
      const html = draw({ ...post, videoId })
      expect(html).not.toContain('data-testid="picture"')
      expect(html).toContain('Test decision')
      expect(html).toContain('Approved 4–1')
      expect(html).toMatch(/<div class="[^"]*bg-\[#134e4a\][^"]*" data-testid="card-picture">/)
    }
  })
})
