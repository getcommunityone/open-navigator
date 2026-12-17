// #4210: which actions each record page gets, the nothing-available case, and the county and school-district case.
import type { ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => {} }) }))
vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })), post: vi.fn(), delete: vi.fn() } }))

import RecordActions, { DonateLinkView, RecordActionsView } from './RecordActions'
import { curatedTopicOf, hasAnyAction, officialsCity, placeToLookUp, recordActionPlan, validEin, withGiving, withPlace } from './recordActionPlan'

function render(ui: ReactElement): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return renderToStaticMarkup(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>)
}

const ON = { enabled: true, communityone_slug: 'communityone', webhook_token: null }

describe('recordActionPlan: which actions each record gets', () => {
  it('a decision on a city gets its officials, and no follow-place without a jurisdiction_id', () => {
    const p = recordActionPlan({ kind: 'decision', placeName: 'Tuscaloosa', jurisdictionType: 'city', stateCode: 'al', city: 'Tuscaloosa' })
    expect(p.officials).toEqual({ stateCode: 'AL', city: 'Tuscaloosa' })
    expect(p.place).toBeNull()
    expect(p.topic).toBeNull()
    expect(p.donate).toBeNull()
  })

  it('a decision or meeting follows the place looked up by its state and city', () => {
    const p = recordActionPlan({ kind: 'meeting', placeName: 'Tuscaloosa', jurisdictionType: 'city', stateCode: 'AL' })
    expect(placeToLookUp(p)).toEqual({ state: 'AL', city: 'Tuscaloosa' })
    const city = { jurisdiction_id: 'tuscaloosa_0177256', name: 'Tuscaloosa', jurisdiction_type: 'city' }
    expect(withPlace(p, city, 'city').place).toEqual({ id: 'tuscaloosa_0177256', name: 'Tuscaloosa' })
    expect(withPlace(p, city, null).place?.id).toBe('tuscaloosa_0177256')
    expect(withPlace(p, null, 'city').place).toBeNull()
    expect(withPlace(p, undefined, 'city').place).toBeNull()
  })

  it('never follows a different government with the same name', () => {
    const town = recordActionPlan({ kind: 'meeting', placeName: 'Auburn', jurisdictionType: 'town', stateCode: 'MA' })
    expect(withPlace(town, { jurisdiction_id: 'x', name: 'Auburn', jurisdiction_type: 'city' }, 'town').place).toBeNull()
    expect(withPlace(town, { jurisdiction_id: 'x', name: 'Auburn', jurisdiction_type: 'county' }, null).place).toBeNull()
  })

  it('asks for no place when the record has its id, or is a county', () => {
    expect(placeToLookUp(recordActionPlan({ kind: 'body', jurisdictionId: 'tuscaloosa_0177256', placeName: 'Tuscaloosa city', stateCode: 'AL' }))).toBeNull()
    expect(placeToLookUp(recordActionPlan({ kind: 'decision', placeName: 'Tuscaloosa County', jurisdictionType: 'county', stateCode: 'AL' }))).toBeNull()
  })

  it('a board with the place id gets officials, then follow the place', () => {
    const p = recordActionPlan({ kind: 'body', jurisdictionId: 'tuscaloosa_0177256', placeName: 'Tuscaloosa city', stateCode: 'AL' })
    expect(p.officials).toEqual({ stateCode: 'AL', city: 'Tuscaloosa' })
    expect(p.place).toEqual({ id: 'tuscaloosa_0177256', name: 'Tuscaloosa' })
  })

  it('a bill gets no officials and no place; it gets the topic only when it has a curated one', () => {
    const none = recordActionPlan({ kind: 'bill', placeName: 'Alabama', stateCode: 'AL', jurisdictionId: 'x' })
    expect(none.officials).toBeNull()
    expect(none.place).toBeNull()
    expect(hasAnyAction(none)).toBe(false)
    const withTopic = recordActionPlan({ kind: 'bill', topic: { slug: 'data-centers', name: 'Data centers' } })
    expect(withTopic.topic).toEqual({ slug: 'data-centers', name: 'Data centers' })
  })

  it('a question and a topic page get the topic follow, never officials', () => {
    for (const kind of ['question', 'topic'] as const) {
      const p = recordActionPlan({ kind, placeName: 'Tuscaloosa', jurisdictionType: 'city', stateCode: 'AL', topic: { slug: 'data-centers', name: 'Data centers' } })
      expect(p.topic?.slug).toBe('data-centers')
      expect(p.officials).toBeNull()
    }
  })

  it('an organization gets a donate action only with a valid 9-digit EIN and only when it is not a company', () => {
    expect(recordActionPlan({ kind: 'organization', ein: '12-3456789', orgName: 'River Trust', stateCode: 'al' }).donate).toEqual({ ein: '123456789', name: 'River Trust', stateCode: 'AL' })
    for (const ein of [null, '', '1234', '12345678X']) {
      expect(recordActionPlan({ kind: 'organization', ein, orgName: 'River Trust' }).donate).toBeNull()
    }
    expect(recordActionPlan({ kind: 'organization', ein: '123456789', orgName: 'Acme', isCompany: true }).donate).toBeNull()
    expect(validEin('123456789')).toBe('123456789')
  })

  it('curatedTopicOf serves only curated topics with a slug', () => {
    const topics = [
      { topic_id: 1, name: 'Data centers', query_id: 'data-centers', source: 'curated' },
      { topic_id: 2, name: 'Parks', query_id: 'parks', source: 'civicsearch' },
      { topic_id: 3, name: 'No slug', query_id: null, source: 'curated' },
    ]
    expect(curatedTopicOf(topics, 1)).toEqual({ slug: 'data-centers', name: 'Data centers' })
    expect(curatedTopicOf(topics, 2)).toBeNull()
    expect(curatedTopicOf(topics, 3)).toBeNull()
    expect(curatedTopicOf(topics, null)).toBeNull()
    expect(curatedTopicOf(undefined, 1)).toBeNull()
  })
})

describe('county and school-district records', () => {
  it('shows no city officials on a county, a school district or a state record', () => {
    for (const jurisdictionType of ['county', 'school_district', 'state']) {
      expect(officialsCity({ placeName: 'Tuscaloosa County', jurisdictionType, stateCode: 'AL', city: 'Tuscaloosa' })).toBeNull()
    }
  })

  it('with no type, refuses a name that says county or school board; keeps the follow-place', () => {
    for (const placeName of ['Tuscaloosa County', 'Tuscaloosa City Schools', 'Jefferson Parish', 'Hoover Board of Education']) {
      const p = recordActionPlan({ kind: 'body', jurisdictionId: 'j_1', placeName, stateCode: 'AL' })
      expect(p.officials).toBeNull()
      expect(p.place?.id).toBe('j_1')
    }
  })

  it('needs a two-letter state code and a name', () => {
    expect(officialsCity({ placeName: 'Tuscaloosa', jurisdictionType: 'city', stateCode: null })).toBeNull()
    expect(officialsCity({ placeName: null, jurisdictionType: null, stateCode: 'AL' })).toBeNull()
  })
})

describe('what renders', () => {
  it('shows nothing, not even the heading, when no action is available', () => {
    expect(render(<RecordActions kind="bill" placeName="Alabama" stateCode="AL" />)).toBe('')
    expect(render(<RecordActions kind="decision" placeName="Tuscaloosa County" jurisdictionType="county" stateCode="AL" />)).toBe('')
    expect(render(<RecordActions kind="organization" ein="12" orgName="River Trust" />)).toBe('')
  })

  it('renders the heading and loads nothing before the block is near the screen', () => {
    const html = render(<RecordActions kind="body" jurisdictionId="t_1" placeName="Tuscaloosa" stateCode="AL" />)
    expect(html).toContain('What you can do')
    expect(html).not.toContain('Loading who to contact')
  })

  it('the officials come first, then the place follow, with the general subject when there is no topic', () => {
    const plan = recordActionPlan({ kind: 'body', jurisdictionId: 'tuscaloosa_0177256', placeName: 'Tuscaloosa', stateCode: 'AL' })
    const html = render(<RecordActionsView plan={plan} />)
    expect(html.indexOf('record-actions-officials')).toBeGreaterThan(-1)
    expect(html.indexOf('record-actions-place')).toBeGreaterThan(html.indexOf('record-actions-officials'))
    expect(html).toContain('Contact your officials in Tuscaloosa')
    expect(html).not.toContain('record-actions-topic')
    expect(html).not.toContain('record-actions-donate')
  })

  it('a topic page renders only the topic follow', () => {
    const html = render(<RecordActionsView plan={recordActionPlan({ kind: 'topic', topic: { slug: 'data-centers', name: 'Data centers' } })} />)
    expect(html).toContain('record-actions-topic')
    expect(html).not.toContain('record-actions-officials')
    expect(html).not.toContain('record-actions-place')
  })

  it('the donate link goes to Every.org by EIN, and is hidden until donations are switched on', () => {
    const nonprofit = { ein: '123456789', name: 'River Trust', stateCode: 'AL' }
    expect(renderToStaticMarkup(<DonateLinkView nonprofit={nonprofit} config={undefined} />)).toBe('')
    expect(renderToStaticMarkup(<DonateLinkView nonprofit={nonprofit} config={{ ...ON, enabled: false }} />)).toBe('')
    const html = renderToStaticMarkup(<DonateLinkView nonprofit={nonprofit} config={ON} />)
    expect(html).toContain('href="https://www.every.org/123456789#donate"')
    expect(html).toContain('Give to River Trust')
  })
})

it('offers no giving while donations are off or not yet known, so an organization page shows no empty heading', () => {
  const plan = recordActionPlan({ kind: 'organization', ein: '12-3456789', orgName: 'River Trust', stateCode: 'AL' })
  expect(plan.donate).not.toBeNull()
  expect(hasAnyAction(withGiving(plan, undefined))).toBe(false)
  expect(hasAnyAction(withGiving(plan, { enabled: false, communityone_slug: null }))).toBe(false)
  expect(hasAnyAction(withGiving(plan, { enabled: true, communityone_slug: 'communityone' }))).toBe(true)
})
