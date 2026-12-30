// The top of a decision's and a meeting's page (#5569): its words, its picture, and what may be quoted.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import { itemMoment } from '../../lib/transcriptMatch'
import MeetingDecisions from './MeetingDecisions'
import RecordTop from './RecordTop'
import { recordAddress } from './ShareRecord'
import { dayBeside, mainTopic, meetingName, resultCounts, voteLabel, voteWords } from './recordText'
import { mayQuote, spokenAt } from './momentWords'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => {} }) }))

const PHOTO = {
  place_photo_id: 'p', jurisdiction_id: 'example_01', image_url: 'https://upload.wikimedia.org/x.jpg', credit_author: 'A Photographer',
  license: 'CC BY-SA 4.0', license_url: 'https://creativecommons.org/licenses/by-sa/4.0', commons_page_url: 'https://commons.wikimedia.org/x', source_property: 'P18',
}

function top(props: Partial<Parameters<typeof RecordTop>[0]>, photo?: typeof PHOTO | null) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  if (photo !== undefined) qc.setQueryData(['place-photo', 'example_01'], { jurisdiction_id: 'example_01', available: true, photo })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <RecordTop
          title="Road contract"
          town={{ label: 'Example City, Alabama', id: 'example_01', name: 'Example City', stateCode: 'AL' }}
          save={{ id: 'd1', headline: 'Road contract', place: 'Example City, Alabama', date: null }}
          path="/decisions/d1"
          {...props}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('the picture', () => {
  it('is the recording’s own still, and says so', () => {
    const html = top({ videoId: 'abcdefghijk' })
    expect(html).toContain('https://i.ytimg.com/vi/abcdefghijk/')
    expect(html).toContain('From the meeting’s recording')
  })

  it('is the town’s photo, credited, when there is no recording', () => {
    const html = top({ videoId: null }, PHOTO)
    expect(html).toContain(PHOTO.image_url)
    expect(html).toContain('A Photographer')
    expect(html).toContain('CC BY-SA 4.0')
  })

  it('is left out when there is neither', () => {
    const html = top({ videoId: null }, null)
    expect(html).not.toContain('<img')
    expect(html).not.toContain('record-credit')
  })
})

describe('the words on the picture', () => {
  it('stay put when a button on it takes the focus: the box can’t be scrolled', () => {
    expect(top({ videoId: 'abcdefghijk' })).toMatch(/<div class="[^"]*\boverflow-clip\b[^"]*" data-testid="record-face">/)
  })

  it('give the kind of meeting only when the meeting’s own name doesn’t', () => {
    const at = (label: string) => top({ meeting: { label, to: '/meetings/1' }, kind: 'City Council' })
    expect(at('Planning Board, May 20, 2025')).toContain('data-testid="meeting-type"')
    expect(at('Example City Council, May 20, 2025')).not.toContain('data-testid="meeting-type"')
  })
})

describe('the words of a result', () => {
  it('gives a vote only when one was counted', () => {
    expect(voteLabel(4, 0)).toBe('4–0 vote')
    expect(voteLabel(0, 7)).toBe('0–7 vote')
    expect(voteLabel(0, 0)).toBeNull()
    expect(voteWords('Denied', 0, 0)).toBe('No vote count recorded')
    expect(voteWords('Approved', null, null)).toBe('No vote count recorded')
    expect(voteWords('Discussed', null, null)).toBeNull()
  })

  it('gives the one side the record counts, and never calls the other 0', () => {
    expect(voteWords('Approved', 8, null)).toBe('8 yes votes recorded')
    expect(voteWords('Approved', null, 1)).toBe('1 no vote recorded')
    expect(voteWords('Approved', 0, null)).toBe('No vote count recorded')
  })

  it('names a meeting by its body and date, once', () => {
    expect(meetingName('City Council', '2026-12-14')).toBe('City Council, December 14, 2026')
    expect(meetingName('City Council December 14, 2026', '2026-12-14')).toBe('City Council December 14, 2026')
    expect(meetingName('City Council 12/14/26', '2026-12-14')).toBe('City Council 12/14/26')
    // A year in the name is not a date: the day is still given.
    expect(meetingName('Leadership Academy Graduation 2026', '2026-05-07')).toBe('Leadership Academy Graduation 2026, May 7, 2026')
    expect(meetingName('City Council May 2026', '2026-05-07')).toBe('City Council May 2026, May 7, 2026')
    expect(meetingName('City Council', null)).toBe('City Council')
    expect(meetingName('  ', null)).toBe('Public meeting')
  })

  it.each(['Council 12/28/2026', 'Council 12.02.26', '2026-12-07 Council', 'Board - 12 October 2026', 'Sept 14, 2026 Board', 'December 17th, Council'])(
    'gives no second day beside a title that has one: %s', (title) => expect(dayBeside(title, '2026-12-29')).toBeNull(),
  )

  it('gives the day beside a title that has none', () => {
    expect(dayBeside('City of Example Public Meeting', '2026-11-18')).toBe('November 18, 2026')
    expect(dayBeside('Policy Committee 2026 (35th Session)', '2026-11-18')).toBe('November 18, 2026')
    expect(dayBeside('Council', null)).toBeNull()
  })

  it('counts every decision once, and "Not approved" is never an approval', () => {
    const c = resultCounts([{ outcome: 'Approved' }, { outcome: 'Not approved' }, { outcome: 'Tabled' }, { outcome: null }])
    expect(c.map((r) => `${r.count} ${r.word}`)).toEqual(['1 approved', '1 denied', '1 on hold', '1 other'])
  })

  it('gives a meeting a topic only when most of its decisions share it', () => {
    expect(mainTopic([{ primary_theme: 'Roads' }, { primary_theme: 'Roads' }, { primary_theme: 'Zoning' }])).toBe('Roads')
    expect(mainTopic([{ primary_theme: 'Roads' }, { primary_theme: 'Zoning' }])).toBeNull()
    expect(mainTopic([])).toBeNull()
  })
})

describe('Share', () => {
  it('gives our own page, without the reader’s place in it', () => {
    expect(recordAddress('/meetings/82196?t=754#summary', 'https://example.org')).toBe('https://example.org/meetings/82196')
  })
})

describe('the decisions of a meeting', () => {
  it('shows the first six and offers the rest', () => {
    const all = Array.from({ length: 9 }, (_, i) => ({ event_decision_id: `d${i}`, headline: `Item ${i}`, outcome: 'Approved' }))
    const html = renderToStaticMarkup(<MemoryRouter><MeetingDecisions decisions={all} /></MemoryRouter>)
    expect(html.split('<li').length - 1).toBe(6)
    expect(html).toContain('Show all 9')
  })
})

describe('the words spoken (#5569)', () => {
  const cues = [
    { start: 0, text: 'good evening' },
    { start: 100, text: '>> [clears throat] The next item is the paving contract' },
    { start: 105, text: 'for the north side of the city, item four' },
    { start: 170, text: 'later words' },
  ]

  it('are the transcript’s own, from the moment on, without speaker marks and noises', () => {
    expect(spokenAt(cues, 100)).toBe('The next item is the paving contract for the north side of the city, item four')
  })

  it('are given once when the captions roll, sending each line again with the next one added', () => {
    const rolling = [
      { start: 427.67, text: '&gt;&gt; Got a motion and a second. All in favor?' },
      { start: 427.68, text: '&gt;&gt; Got a motion and a second. All in favor? Motion passes. Agenda item number six,' },
      { start: 430.309, text: 'Motion passes. Agenda item number six,' },
      { start: 430.319, text: 'Motion passes. Agenda item number six, approve of minor public works' },
      { start: 432.309, text: 'approve of minor public works' },
      { start: 432.319, text: 'approve of minor public works contract and [clears throat] construction' },
    ]
    expect(spokenAt(rolling, 429)).toBe('Got a motion and a second. All in favor? Motion passes. Agenda item number six, approve of minor public works contract and construction')
  })

  it('keep a word that was said twice', () => {
    const twice = [
      { start: 10, text: 'all in favor say aye' },
      { start: 12, text: 'aye aye' },
      { start: 14, text: 'aye motion carries thank you' },
    ]
    expect(spokenAt(twice, 10)).toBe('all in favor say aye aye aye aye motion carries thank you')
  })

  it('are nothing when nothing was said there', () => {
    expect(spokenAt(cues, 60)).toBeNull()
    expect(spokenAt(cues, 170)).toBeNull()
    expect(spokenAt([], 0)).toBeNull()
  })

  it.each([
    'the house at (address removed) is next',
    'my name is Pat and I am here tonight',
    'we have 214 example street on the list',
    'next is Pat Q. Example with a request',
    'the students will read their letters now',
    'we appointed Ms. Jane Example to the commission',
    'Good evening, Jane Example, here about item four',
    'Good afternoon council. I am Jane Example and I have two matters',
    'the application is new and Pat is the agent',
    'wells on a property located on the east side',
  ])('are held back: %s', (quote) => {
    expect(mayQuote(quote, 'Road contract')).toBe(false)
  })

  it.each([
    'Good afternoon, council. Good afternoon. Today we ask to apply for a grant',
    'Yes, sir. Good afternoon. Good afternoon, Council. This is for a service contract',
    'the City of Example Parks Department asks for a new truck',
  ])('may be quoted: %s', (quote) => {
    expect(mayQuote(quote, 'Road contract')).toBe(true)
  })

  it('are held back when the decision itself is about children or an address', () => {
    expect(mayQuote('the next item is the paving contract', 'Middle school crossing')).toBe(false)
    expect(mayQuote('the next item is the paving contract', 'Rezoning at (address removed)')).toBe(false)
    for (const area of ['Census tract 125.02', 'the Census block bounded by 6th St, 7th St, 19th Ave and 20th Ave (ZIP 35401)', 'northeast Springfield near Main St and I-20', 'west Springfield', 'the Springfield area', 'the Springfield area (ZIP 35404)', 'the Winston-Salem area', 'the Stratford-upon-Avon area', 'the Example charter area near Main St'])
      expect(mayQuote('the next item is the paving contract', `Rezoning of a home in ${area}`), area).toBe(false)
    expect(mayQuote('the next item is the paving contract', 'Paving in the downtown area and in north side parks')).toBe(true)
    expect(mayQuote('the next item is the paving contract', 'Rezoning of an address (not shown)')).toBe(false)
    expect(mayQuote('the next item is the paving contract', 'Paving contract')).toBe(true)
  })
})

describe('itemMoment (#5569)', () => {
  const item = 'Paving contract for Maple corridor. The council awarded a paving contract for the Maple corridor.'
  const talk = (at: number, text: string) => Array.from({ length: 100 }, (_, i) => ({ start: i * 10, text: i * 10 === at ? text : 'thank you for coming' }))

  it('uses the clip’s start only when the item’s words are heard there', () => {
    const cues = talk(500, 'paving on the maple corridor contract')
    expect(itemMoment(cues, item, 490)?.startSeconds).toBe(490)
    expect(itemMoment(talk(0, ''), item, 490)).toBeNull()
    expect(itemMoment(cues, item, null)?.startSeconds ?? null).toBe(itemMoment(cues, item)?.startSeconds ?? null)
  })
})
