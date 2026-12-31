// @vitest-environment node
// A meeting in Home's feed (#5479, #5532). Every record here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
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

import { TONE_CLASS } from '../record/recordText'
import FeedPostCard, { watchLabel } from './FeedPostCard'

const post: FeedPost = {
  key: 'm5', date: '2026-01-02', place: 'Testville, AL', placeUrl: '/jurisdiction/testville_0100001', body: 'City Council', topic: 'Housing and zoning', headline: 'Test decision', sentence: null, excerpt: null,
  excerptLabel: null, outcome: 'Approved', vote: '4–1 vote', note: null, subject: null, videoId: 'abcdefghijk', startSeconds: null, meetingUrl: '/meetings/5',
  decisionUrl: '/decisions/d1', decisionId: 'd1', placeId: 'testville_0100001', townName: 'Testville', stateCode: 'AL',
}
const draw = (p: FeedPost, followed?: ReadonlySet<string>, photo?: unknown) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  if (photo !== undefined) qc.setQueryData(['place-photo', p.placeId], { photo })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <FeedPostCard post={p} followed={followed} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('a Home card whose record names its town', () => {
  it('shows what it is, its topic, the headline, the place, the result and its vote on the picture, then the sentence and what to do', () => {
    const html = draw({ ...post, sentence: 'The council approved a test decision.' })
    const marks = ['data-testid="card-picture"', 'data-testid="picture"', 'Public meeting</span>', 'data-testid="card-topic">Housing and zoning<', 'Test decision</a></h3>', '>Testville, AL</a> · City Council', 'data-testid="card-outcome">Approved<', 'data-testid="card-vote">4–1 vote<', 'data-testid="card-sentence"', 'The council approved a test decision.', 'data-testid="card-row"', '>Details<', 'aria-label="Save: Test decision"', '>Share<', 'aria-label="Source:', 'data-testid="follow"']
    const at = marks.map((m) => html.indexOf(m))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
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

  it('gives Follow a line of its own, so its email line and sign-in prompt move no other button', () => {
    const html = draw(post)
    expect(html).toContain('data-in-row="true"')
    const row = html.slice(html.indexOf('data-testid="card-row"'))
    expect(row.indexOf('aria-label="Save: Test decision"')).toBeLessThan(row.indexOf('data-testid="card-follow"'))
    expect(html).toMatch(/<span class="[^"]*\bw-full\b[^"]*" data-testid="card-follow">/)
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
    expect(html).toContain('4–1 vote')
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

  it('has its sentence in sight with the AI label beside it, never behind a button', () => {
    const html = draw({ ...post, sentence: 'A test sentence.' })
    expect(html).toMatch(/data-testid="card-sentence"[^>]*>.*>Summary<.*A test sentence\.<\/p>/)
    expect(html).not.toContain('aria-expanded')
    // Nothing on record: no label over nothing.
    expect(draw(post)).not.toContain('>Summary<')
  })

  it('gives each result the site’s own colour for it, with the word always there (#5861)', () => {
    const badge = (outcome: string) => /<span class="([^"]*)" data-testid="card-outcome">([^<]*)</.exec(draw({ ...post, outcome }))!
    const [approved, denied] = [badge('Approved'), badge('Denied')]
    expect([approved[2], denied[2]]).toEqual(['Approved', 'Denied'])
    expect(approved[1]).toContain(TONE_CLASS.approved)
    expect(denied[1]).toContain(TONE_CLASS.denied)
    expect(badge('On hold')[1]).toContain(TONE_CLASS.held)
    expect(badge('Referred to staff')[1]).toContain(TONE_CLASS.neutral)
  })

  it('sets a long headline a size smaller on a phone, in the same words (#5863)', () => {
    const long = `Test decision ${'about a very long matter '.repeat(5)}`.trim()
    const size = (headline: string) => /<h3 class="([^"]*)"/.exec(draw({ ...post, headline }))![1]
    expect(size('Test decision')).toContain('text-xl')
    expect(size(long)).toContain('text-lg')
    expect(size(long)).toContain('min-[640px]:text-2xl')
    expect(draw({ ...post, headline: long })).toContain(long)
  })

  it('opens the town’s own page from the town’s name, over the picture’s own link', () => {
    const html = draw(post)
    expect(html).toMatch(/<a [^>]*href="\/jurisdiction\/testville_0100001"[^>]*>Testville, AL<\/a>|<a [^>]*class="relative [^"]*"[^>]*href="\/jurisdiction\/testville_0100001"/)
    expect(draw({ ...post, placeUrl: null })).not.toContain('href="/jurisdiction/')
  })

  it('names its source, which opens our own page for the record', () => {
    const html = draw(post)
    expect(html).toMatch(/<a [^>]*aria-label="Source: meeting recording, and how we read it: Test decision"[^>]*href="\/decisions\/d1"|<a [^>]*href="\/decisions\/d1"[^>]*aria-label="Source: meeting recording/)
  })

  it('says why it is in the reader’s own list, when it is told', () => {
    expect(draw({ ...post, why: 'Because you follow Testville' })).toContain('data-testid="card-why">Because you follow Testville</p>')
    expect(draw(post)).not.toContain('data-testid="card-why"')
  })

  it('with no recording we can show, has the town’s own photo and its credit', () => {
    const photo = { place_photo_id: 'photo-1', jurisdiction_id: 'testville_0100001', image_url: 'https://example.org/testville.jpg', credit_author: 'Test Photographer', license: 'CC BY 4.0', license_url: null, commons_page_url: 'https://example.org/file', source_property: null }
    for (const videoId of [null, 'facebook:123']) {
      const html = draw({ ...post, videoId }, undefined, photo)
      expect(html).not.toContain('data-testid="picture"')
      expect(html).toContain('src="https://example.org/testville.jpg"')
      expect(html).toMatch(/data-testid="card-credit">.*Test Photographer/)
      expect(html).not.toContain('AI illustration')
    }
  })

  it('with no recording and no photo, has a drawing for its topic that says it is an illustration', () => {
    const html = draw({ ...post, videoId: null }, undefined, null)
    expect(html).toContain('data-story-picture=')
    expect(html).toMatch(/data-testid="card-credit">.*AI illustration/)
    // The recording's own picture needs neither.
    expect(draw(post, undefined, null)).not.toContain('data-testid="card-credit"')
  })

  it('gives a meeting we hold only an agenda for a small card with no picture (#5777)', () => {
    const html = draw({ ...post, headline: 'Public meeting', topic: null, outcome: null, vote: null, videoId: null, recordsOnly: true, meetingUrl: 'https://example.gov/agenda', decisionUrl: null, decisionId: null, note: 'Posted on the government’s website' })
    expect(html).toContain('data-testid="card-records"')
    expect(html).not.toContain('data-testid="card-picture"')
    expect(html).not.toContain('data-testid="card-credit"')
    expect(html).not.toContain('<img')
    expect(html).toContain('View the source')
  })
})
