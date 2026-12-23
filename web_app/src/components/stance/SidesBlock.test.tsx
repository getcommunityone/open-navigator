import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import SidesBlock, { SideColumn, type Passage } from './SidesBlock'
import { passageLink, passageVideo, watchLabel } from './passages'

// Test-only wording: nothing here is served by the app.
const p = (quote: string, extra: Partial<Passage> = {}): Passage => ({ quote, jurisdictionName: 'Testville', ...extra })

describe('SidesBlock', () => {
  it('renders nothing without sides, or when either side is empty', () => {
    expect(renderToStaticMarkup(<SidesBlock sides={undefined} />)).toBe('')
    expect(renderToStaticMarkup(<SidesBlock sides={{ for: [p('a')], against: [] }} />)).toBe('')
    expect(renderToStaticMarkup(<SidesBlock sides={{ for: [], against: [p('b')] }} />)).toBe('')
  })
  it('shows both columns with the quote, its source and a timestamped link', () => {
    const html = renderToStaticMarkup(
      <SidesBlock
        sides={{
          for: [p('quote-for', { speakerRole: 'Resident', meetingDate: '2025-01-02', videoUrl: 'https://example.test/v?id=1', startSeconds: 95 })],
          against: [p('quote-against')],
        }}
      />,
    )
    expect(html).toContain('What was said for')
    expect(html).toContain('What was said against')
    expect(html).toContain('stance-side--for')
    expect(html).toContain('stance-side--against')
    expect(html).toContain('data-side="for"')
    expect(html).toContain('data-side="against"')
    expect(html).toContain('quote-for')
    expect(html).toContain('Resident')
    expect(html).toContain('t=95s')
    expect(html).not.toContain('undefined')
  })
  it('caps each side at two quotes with a control for the rest', () => {
    const many = [p('q1'), p('q2'), p('q3')]
    const html = renderToStaticMarkup(<SidesBlock sides={{ for: many, against: [p('x')] }} />)
    expect(html).toContain('q2')
    expect(html).not.toContain('q3')
    expect(html).toContain('Show 1 more')
  })
  it('adds a start time only when it is known', () => {
    expect(passageLink(p('q', { videoUrl: 'https://example.test/v' }))).toBe('https://example.test/v')
    expect(passageLink(p('q'))).toBeNull()
  })
})

// #1676: the label promises a moment only when the start time is known, and a YouTube recording plays in the page.
describe('the watch control', () => {
  const yt = 'https://www.youtube.com/watch?v=abcdefghijk'
  it('reads "Watch this moment" only when the start time is known', () => {
    expect(watchLabel(p('q', { videoUrl: yt, startSeconds: 95 }))).toBe('Watch this moment')
    expect(watchLabel(p('q', { videoUrl: yt, startSeconds: 0 }))).toBe('Watch this moment')
    expect(watchLabel(p('q', { videoUrl: yt }))).toBe('Watch the meeting')
    expect(watchLabel(p('q', { videoUrl: yt, startSeconds: null }))).toBe('Watch the meeting')
  })
  it('treats a start time below zero as not on record', () => {
    expect(watchLabel(p('q', { videoUrl: yt, startSeconds: -5 }))).toBe('Watch the meeting')
    expect(passageVideo(p('q', { videoUrl: yt, startSeconds: -5 }), 'for')).toMatchObject({ start: null })
    expect(passageLink(p('q', { videoUrl: yt, startSeconds: -5 }))).toBe(yt)
  })
  it('never labels an untimed recording as a moment', () => {
    const html = renderToStaticMarkup(<SideColumn title="Spoke for" items={[p('quote-untimed', { videoUrl: yt })]} />)
    expect(html).toContain('Watch the meeting')
    expect(html).not.toContain('Watch this moment')
  })
  it('gives a YouTube recording a play button, not a link that leaves the page', () => {
    const html = renderToStaticMarkup(<SideColumn title="Spoke for" items={[p('quote-timed', { videoUrl: yt, startSeconds: 95 })]} />)
    expect(html).toMatch(/<button[^>]*class="stance-watch-btn"[^>]*>.*Watch this moment/)
    expect(html).not.toContain('target="_blank"')
  })
  it('keeps a plain link for a recording that is not on YouTube', () => {
    const html = renderToStaticMarkup(<SideColumn title="Spoke for" items={[p('q', { videoUrl: 'https://example.test/v?id=1', startSeconds: 95 })]} />)
    expect(html).toContain('href="https://example.test/v?id=1&amp;t=95s"')
    expect(html).toContain('Watch this moment')
  })
  it('shows no control without a recording', () => {
    const html = renderToStaticMarkup(<SideColumn title="Spoke for" items={[p('q')]} />)
    expect(html).not.toContain('Watch')
  })
  it('hands the player the quote, the speaker, the side and the second it starts', () => {
    const v = passageVideo(p('the words', { videoUrl: yt, startSeconds: 95.7, speakerName: 'Test S.', speakerRole: 'Resident', meetingDate: '2025-01-02', about: 'An item' }), 'for')
    expect(v).toMatchObject({ videoId: 'abcdefghijk', start: 95, quote: 'the words', speakerName: 'Test S.', role: 'Resident', side: 'for', place: 'Testville', date: '2025-01-02', item: 'An item' })
    expect(v?.url).toContain('t=95s')
    expect(passageVideo(p('q', { videoUrl: yt }), 'against')).toMatchObject({ videoId: 'abcdefghijk', start: null, side: 'against' })
    expect(passageVideo(p('q', { videoUrl: 'https://example.test/v' }), 'for')).toBeNull()
    expect(passageVideo(p('q'), 'for')).toBeNull()
  })
})
