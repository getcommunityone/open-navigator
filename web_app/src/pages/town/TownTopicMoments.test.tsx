import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { TopicPlaceMeeting, TopicPlaceMeetings } from '../../api/topics'
import { basisCaption, TopicMomentsBody } from './TownTopicMoments'
import { ANIMAL_SHELTERS, momentLink, ownRows } from '../../utils/townTopicMoments'

const place = { jurisdiction_id: 'testville_0100001', name: 'Testville', state_code: 'AL', jurisdiction_type: 'city' }
const row = (id: string, over: Partial<TopicPlaceMeeting> = {}): TopicPlaceMeeting => ({
  meeting_id: id,
  jurisdiction_id: place.jurisdiction_id,
  meeting_date: '2099-12-15',
  meeting_title: 'City Council',
  url: `/meetings/video/${id}?t=1680`,
  snippet: 'appointed to the <mark>animal shelter</mark> advisory committee',
  youtube_id: id,
  start_seconds: 1680,
  ...over,
})
const data = (items: TopicPlaceMeeting[], total = items.length): TopicPlaceMeetings => ({
  topic: '100017',
  state_code: 'AL',
  available: true,
  total,
  document_total: items.filter((m) => m.kind === 'document').length,
  items,
})
const html = (d: TopicPlaceMeetings) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <TopicMomentsBody data={d} place={place} topic={ANIMAL_SHELTERS} />
    </MemoryRouter>,
  )

describe('TownTopicMoments (#4632)', () => {
  it('shows the newest moments with the quote and a link to that second', () => {
    const out = html(data([row('aaaaaaaaaaa'), row('bbbbbbbbbbb'), row('ccccccccccc'), row('ddddddddddd')], 12))
    expect(out).toContain('Animal shelter in Testville’s meetings')
    expect(out).toMatch(/<mark[^>]*>animal shelter<\/mark>/)
    expect(out).toContain('Watch at 28:00')
    expect(out).toContain('href="/meetings/video/aaaaaaaaaaa?t=1680"')
    expect(out.match(/Watch at/g)).toHaveLength(3)
    expect(out).toContain('All 12 meetings')
    expect(out).toContain('/stories/animal-shelters/alabama?city=Testville')
  })

  it('promises no time when it has none', () => {
    const m = row('eeeeeeeeeee', { start_seconds: null, url: '/meetings/video/eeeeeeeeeee' })
    expect(momentLink(m)).toEqual({ href: '/meetings/video/eeeeeeeeeee', label: 'Open the meeting' })
  })

  it('draws nothing when the place has no such meetings', () => {
    expect(html(data([]))).toBe('')
  })

  it("never shows another government's meeting under this place's name", () => {
    const other = row('fffffffffff', { jurisdiction_id: 'tuscaloosa_01125' })
    expect(ownRows(data([other, row('ggggggggggg')]), place.jurisdiction_id).map((m) => m.meeting_id)).toEqual(['ggggggggggg'])
    expect(html(data([other]))).toBe('')
  })

  it('uses neutral words only', () => {
    const out = html(data([row('hhhhhhhhhhh')]))
    for (const w of ['questions mount', 'slams', 'fights', 'backlash']) expect(out.toLowerCase()).not.toContain(w)
  })

  it('renders meeting documents with external link and no Watch at (#4636)', () => {
    const doc = (id: string, dt: string, type: 'minutes' | 'agenda', url: string): TopicPlaceMeeting => ({
      meeting_id: `doc:${id}`,
      kind: 'document',
      document_type: type,
      jurisdiction_id: place.jurisdiction_id,
      meeting_date: dt,
      meeting_title: 'County Commission',
      url,
      snippet: 'approved $8,400 for the <mark>Animal Shelter</mark> Maintenance Fund',
      youtube_id: null,
      start_seconds: null,
    })
    const out = html(
      data(
        [
          doc('1', '2026-11-04', 'minutes', 'https://public.powerdms.com/TuscaloosaAL/documents/2979701'),
          doc('2', '2026-06-03', 'minutes', 'https://public.powerdms.com/TuscaloosaAL/documents/2831328'),
          doc('3', '2026-06-03', 'agenda', 'https://public.powerdms.com/TuscaloosaAL/documents/2809263'),
          doc('4', '2026-04-01', 'minutes', 'https://public.powerdms.com/TuscaloosaAL/documents/2797703'),
        ],
        4,
      ),
    )
    expect(out).not.toContain('Watch at')
    expect(out).toContain('Open the minutes')
    expect(out).toContain('href="https://public.powerdms.com/TuscaloosaAL/documents/2979701"')
    expect(out).toContain('href="https://public.powerdms.com/TuscaloosaAL/documents/2831328"')
    // Same-day agenda is dropped when minutes exist, so 2026-04-01 minutes fills the 3rd slot.
    expect(out).not.toContain('2809263')
    expect(out).toContain('href="https://public.powerdms.com/TuscaloosaAL/documents/2797703"')
    expect(out).toContain('target="_blank"')
    expect(out).toContain('More on this topic →')
    expect(out).not.toContain('All 4 meetings')
    const docs = [doc('1', '2026-11-04', 'minutes', 'https://public.powerdms.com/TuscaloosaAL/documents/2979701')]
    expect(basisCaption(place.name, ANIMAL_SHELTERS, docs, 4)).toContain('meeting minutes and agendas')
    expect(basisCaption(place.name, ANIMAL_SHELTERS, [...docs, row('aaaaaaaaaaa')], 5)).toContain('captions or meeting minutes and agendas')
  })

  it('blocks non-http document URLs and keeps agendas from different bodies on the same day (#4636)', () => {
    expect(
      momentLink({
        meeting_id: 'doc:bad',
        kind: 'document',
        document_type: 'minutes',
        url: 'javascript:alert(1)',
      }),
    ).toEqual({ href: undefined, label: 'Open the minutes', external: true })

    expect(
      momentLink({
        meeting_id: 'doc:ag',
        kind: 'document',
        document_type: 'agenda',
        url: 'https://example.gov/agenda.pdf',
      }),
    ).toEqual({ href: 'https://example.gov/agenda.pdf', label: 'Open the agenda', external: true })

    expect(
      momentLink({
        meeting_id: 'doc:other',
        kind: 'document',
        document_type: 'attachment',
        url: 'https://example.gov/file.pdf',
      }),
    ).toEqual({ href: 'https://example.gov/file.pdf', label: 'Open the document', external: true })

    const out = html(
      data(
        [
          {
            meeting_id: 'doc:m1',
            kind: 'document',
            document_type: 'minutes',
            jurisdiction_id: place.jurisdiction_id,
            meeting_date: '2026-06-03',
            meeting_title: 'County Commission',
            url: 'https://example.gov/cc-minutes.pdf',
            snippet: '<mark>animal shelter</mark> budget',
          },
          {
            meeting_id: 'doc:a1',
            kind: 'document',
            document_type: 'agenda',
            jurisdiction_id: place.jurisdiction_id,
            meeting_date: '2026-06-03',
            meeting_title: 'Finance Committee',
            url: 'https://example.gov/fin-agenda.pdf',
            snippet: '<mark>animal shelter</mark> hearing',
          },
        ],
        2,
      ),
    )
    expect(out).toContain('cc-minutes.pdf')
    expect(out).toContain('fin-agenda.pdf')
    expect(out).toContain('Open the agenda')
  })

  it('keeps the info trigger outside the section heading (#4782)', () => {
    const out = html(data([row('aaaaaaaaaaa')], 1))
    const h2 = out.match(/<h2[^>]*>([\s\S]*?)<\/h2>/)?.[1] ?? ''
    expect(h2).toBe('Animal shelter in Testville’s meetings')
    expect(out).toContain('aria-label="How this was calculated"')
  })
})
