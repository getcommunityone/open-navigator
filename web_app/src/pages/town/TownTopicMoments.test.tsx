import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { TopicPlaceMeeting, TopicPlaceMeetings } from '../../api/topics'
import { TopicMomentsBody } from './TownTopicMoments'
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
const data = (items: TopicPlaceMeeting[], total = items.length): TopicPlaceMeetings => ({ topic: '100017', state_code: 'AL', available: true, total, items })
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
})
