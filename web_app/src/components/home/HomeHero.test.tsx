// @vitest-environment node
// The band at the top of home (#5484): the question, one search box and the town's weekly email. Every place is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const finder = vi.hoisted(() => ({
  current: { phase: { step: 'idle' } as unknown, answers: {}, look: () => Promise.resolve(), open: () => {}, reset: () => {}, answer: () => {} },
}))

vi.mock('../HeaderSearch', () => ({
  default: (p: { variant?: string; placeholder?: string; onZip?: unknown; place: { city?: string } }) => (
    <form role="search" data-variant={p.variant} data-words={p.placeholder} data-zip={typeof p.onZip} data-city={p.place.city ?? ''} />
  ),
}))
vi.mock('../NewsletterSignup', () => ({
  default: (p: { jurisdictionId: string; placeName: string; buttonLabel?: string; brief?: boolean; showEditionLink?: boolean }) => (
    <button data-signup={p.jurisdictionId} data-brief={String(p.brief)} data-edition-link={String(p.showEditionLink)}>
      {p.buttonLabel ?? 'Subscribe'}
    </button>
  ),
}))
vi.mock('./FindMyTown', async (actual) => ({
  ...(await actual<typeof import('./FindMyTown')>()),
  useTownFinder: () => finder.current,
}))
vi.mock('../../hooks/usePlacePick', () => ({ usePlacePick: () => () => {} }))

import HomeHero, { HERO_SEARCH_WORDS, possessive, weeklyPlaceId, WEEKLY_NO_TOWN } from './HomeHero'

type Props = Parameters<typeof HomeHero>[0]
const draw = (props: Props) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <HomeHero {...props} />
    </MemoryRouter>,
  ).replace(/<style>[\s\S]*?<\/style>/, '')

const town = { stateCode: 'AL', name: 'Testville', id: 'testville_0100001' }

beforeEach(() => {
  finder.current = { ...finder.current, phase: { step: 'idle' }, answers: {} }
})

describe('the top of home with no town chosen', () => {
  const html = draw({ town: null })

  it('leads with the question and says who runs the site', () => {
    expect(html).toMatch(/<h1[^>]*>What is your local government deciding\?<\/h1>/)
    expect(html).toContain('free, from CommunityOne, a nonprofit.')
    expect(html.indexOf('<h1')).toBeLessThan(html.indexOf('role="search"'))
  })

  it('has one search box: the header’s own, in its band style, taking a ZIP', () => {
    expect(html.split('role="search"').length - 1).toBe(1)
    expect(html).toContain('data-variant="hero"')
    expect(html).toContain(`data-words="${HERO_SEARCH_WORDS}"`)
    expect(HERO_SEARCH_WORDS).toBe('Town, ZIP, topic or decision')
    expect(html).toContain('data-zip="function"')
    expect(html.split('<input').length - 1).toBe(0)
  })

  it('offers the weekly email as one button that asks for a town, never for an email address', () => {
    expect(html).toContain('data-testid="home-weekly-pick-town"')
    expect(html).toContain(`>${WEEKLY_NO_TOWN}</button>`)
    expect(WEEKLY_NO_TOWN).toBe('Get your town’s weekly email')
    expect(html).toContain('Choose your town first. One email a week, on Mondays.')
    expect(html).not.toContain('data-signup=')
    expect(html).not.toContain('type="email"')
    expect(html).not.toContain('data-testid="home-weekly-edition"')
  })

  it('shows our own city hall picture with its credit', () => {
    expect(html).toContain('data-story-picture="city-hall"')
    expect(html).toContain('/story-photos/city-hall-400.webp')
    expect(html).toContain('AI illustration')
    expect(html).toContain('via Google Gemini')
  })

  it('keeps the #town anchor, on the weekly email block', () => {
    expect(html).toMatch(/<div id="town"[^>]*data-testid="home-weekly"/)
  })
})

describe('the top of home with a town', () => {
  it('names the town on the button, which is the site’s own weekly email sign-up, and links its edition', () => {
    const html = draw({ town, place: { stateCode: 'AL', city: 'Testville' } })
    expect(html).toContain('data-signup="testville_0100001"')
    expect(html).toContain('>Get Testville’s weekly email</button>')
    expect(html).toContain('data-brief="true"')
    expect(html).toContain('data-edition-link="false"')
    expect(html).toMatch(/<a[^>]*data-testid="home-weekly-edition"[^>]*href="\/this-week\/testville_0100001"|<a[^>]*href="\/this-week\/testville_0100001"[^>]*data-testid="home-weekly-edition"/)
    expect(html).not.toContain('data-testid="home-weekly-pick-town"')
    expect(html).not.toContain('type="email"')
    expect(html).toContain('data-city="Testville"')
  })

  it('uses the record’s id for a town the address names, when it is a city or a town', () => {
    const named = { stateCode: 'AL', name: 'Testville' }
    expect(draw({ town: named, record: { jurisdiction_id: 'testville_0100001', jurisdiction_type: 'city' } })).toContain('data-signup="testville_0100001"')
    expect(draw({ town: named, record: { jurisdiction_id: 'testtown_0100002', jurisdiction_type: 'town' } })).toContain('data-signup="testtown_0100002"')
  })

  it('offers no sign-up for a town we hold no record of, or while its record loads', () => {
    for (const record of [undefined, null, { jurisdiction_id: 'c_01001', jurisdiction_type: 'county' }]) {
      const html = draw({ town: { stateCode: 'AL', name: 'Nowhere' }, record })
      expect(html).not.toContain('data-signup=')
      expect(html).not.toContain('data-testid="home-weekly-pick-town"')
      expect(html).not.toContain('data-testid="home-weekly-edition"')
      expect(html).toContain('id="town"')
    }
  })
})

describe('a ZIP typed in the box', () => {
  it('shows nothing under the box until one is looked up', () => {
    expect(draw({ town: null })).not.toContain('data-testid="home-hero-zip"')
  })

  it('says it is looking', () => {
    finder.current = { ...finder.current, phase: { step: 'looking' } }
    expect(draw({ town: null })).toMatch(/data-testid="home-hero-zip"[\s\S]*role="status"[^>]*>Finding the town for ZIP code/)
  })

  it('offers the towns a ZIP can be in, as "Find your town" does', () => {
    const loc = (city: string) => ({ state: 'AL', county: 'Test County', city })
    finder.current = {
      ...finder.current,
      phase: { step: 'answer', answer: { kind: 'choose', zip: '00001', choices: [{ label: 'Testville, AL', loc: loc('Testville') }, { label: 'Otherton, AL', loc: loc('Otherton') }] } },
    }
    const html = draw({ town: null })
    expect(html).toContain('data-testid="home-hero-zip"')
    expect(html).toContain('ZIP code 00001 can cover more than one place. Which one is home?')
    expect(html).toContain('>Testville, AL</button>')
    expect(html).toContain('>Otherton, AL</button>')
  })

  it('says so when a ZIP is not found or the lookup failed', () => {
    finder.current = { ...finder.current, phase: { step: 'answer', answer: { kind: 'none' } } }
    expect(draw({ town: null })).toMatch(/role="alert"[^>]*>We couldn’t find that ZIP code\. Try your city and state instead\./)
    finder.current = { ...finder.current, phase: { step: 'failed' } }
    expect(draw({ town: null })).toMatch(/role="alert"[^>]*>We couldn’t look that up right now\. Please try again\./)
  })
})

describe('the words on the button', () => {
  it.each([
    ['Testville', 'Testville’s'],
    ['Test County', 'Test County’s'],
    ['Athens', 'Athens’'],
    ['ST. LOUIS', 'ST. LOUIS’'],
  ])('%s -> %s', (name, want) => expect(possessive(name)).toBe(want))
})

describe('which record the weekly email is for', () => {
  it('is the saved place’s own id first', () => {
    expect(weeklyPlaceId(town, { jurisdiction_id: 'other_1', jurisdiction_type: 'city' })).toBe('testville_0100001')
  })
  it('else the record of a city or town, never a county or a district found by name', () => {
    const named = { stateCode: 'AL', name: 'Testville' }
    expect(weeklyPlaceId(named, { jurisdiction_id: 'a_1', jurisdiction_type: 'city' })).toBe('a_1')
    expect(weeklyPlaceId(named, { jurisdiction_id: 'a_2', jurisdiction_type: 'town' })).toBe('a_2')
    expect(weeklyPlaceId(named, { jurisdiction_id: 'a_3', jurisdiction_type: 'county' })).toBeUndefined()
    expect(weeklyPlaceId(named, { jurisdiction_id: 'a_4', jurisdiction_type: 'school_district' })).toBeUndefined()
    expect(weeklyPlaceId(named, { jurisdiction_id: 'a_5' })).toBeUndefined()
    expect(weeklyPlaceId(named, null)).toBeUndefined()
    expect(weeklyPlaceId(named, undefined)).toBeUndefined()
  })
})
