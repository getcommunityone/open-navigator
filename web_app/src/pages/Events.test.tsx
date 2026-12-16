// #4143: /events shows no made-up event, says there is no calendar, and links only to pages that hold real meetings.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const topics = vi.hoisted(() => ({
  value: { live: [] as { id: string; title: string }[], pending: false, failed: false },
}))
vi.mock('../hooks/useTopicStories', () => ({ useTopicStories: () => topics.value }))

import Events from './Events'

const html = (url: string) =>
  renderToStaticMarkup(
    <MemoryRouter initialEntries={[url]}>
      <Events />
    </MemoryRouter>,
  ).replace(/&amp;/g, '&')

describe('Events', () => {
  beforeEach(() => {
    topics.value = { live: [{ id: 'data-centers', title: 'Data centers' }, { id: 'traffic-safety', title: 'Traffic safety' }], pending: false, failed: false }
  })

  it('shows no made-up event and no dead calendar link', () => {
    const out = html('/events')
    for (const gone of ['City Council Meeting', 'Community Health Fair', '123 Main St', 'May 5', 'Registration Open', 'filter=upcoming', 'Coming Soon'])
      expect(out).not.toContain(gone)
    expect(out).toContain('have an events calendar yet')
  })

  it("links each live topic to its Coming up screen, and Places for meetings", () => {
    const out = html('/events')
    expect(out).toContain('href="/stories/data-centers?screen=upcoming"')
    expect(out).toContain('href="/stories/traffic-safety?screen=upcoming"')
    expect(out).toContain('href="/jurisdictions"')
  })

  it('names the place and carries it into every link', () => {
    const out = html('/events?state=al&city=Tuscaloosa')
    expect(out).toContain('Events · Tuscaloosa, AL')
    expect(out).toContain('href="/stories/data-centers?state=AL&city=Tuscaloosa&screen=upcoming"')
    expect(out).toContain('href="/jurisdictions?state=AL&city=Tuscaloosa"')
  })

  it('drops a state that is not one, and a city without a state', () => {
    const out = html('/events?state=ZZ&city=Nowhere')
    expect(out).not.toContain('Nowhere')
    expect(out).toContain('href="/jurisdictions"')
  })

  it('says when the topics could not be loaded', () => {
    topics.value = { live: [], pending: false, failed: true }
    expect(html('/events')).toContain('load the topics')
  })
})
