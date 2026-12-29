// @vitest-environment node
// The band at the top of home (#5484): the question, one search box and the town's weekly email. Every place is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const finder = vi.hoisted(() => ({
  current: { phase: { step: 'idle' } as unknown, answers: {}, look: () => Promise.resolve(true), open: () => {}, reset: () => {}, answer: () => {} },
}))

vi.mock('../HeaderSearch', () => ({
  default: (p: { variant?: string; placeholder?: string; onZip?: unknown; onEdit?: unknown; place: { city?: string; stateCode?: string } }) => (
    <form role="search" data-variant={p.variant} data-words={p.placeholder} data-zip={typeof p.onZip} data-edit={typeof p.onEdit} data-city={p.place.city ?? ''} data-state={p.place.stateCode ?? ''} />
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

import HomeHero, { HERO_SEARCH_WORDS, heroSearchPlace, heroZipProblem, possessive, weeklyPlaceId, WEEKLY_NO_TOWN } from './HomeHero'

type Props = Parameters<typeof HomeHero>[0]
const draw = (props: Omit<Props, 'photo'> & Partial<Pick<Props, 'photo'>>) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <HomeHero photo={null} {...props} />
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
  })

  it('shows our own city hall picture with its credit, and lets the browser choose the file by screen', () => {
    expect(html).toContain('data-story-picture="city-hall"')
    expect(html).toContain('srcSet="/story-photos/city-hall-400.webp 400w, /story-photos/city-hall.webp 1344w"')
    expect(html).toContain('sizes="100vw"')
    expect(html).toContain('AI illustration')
    expect(html).toContain('via Google Gemini')
    // It says nothing the words don't, and nothing in its layer can take focus.
    expect(html).toMatch(/<div class="hh-pic" aria-hidden="true"><img [^>]*alt=""/)
  })

  it('tells the box when the reader edits, so an old ZIP answer is cleared', () => {
    expect(html).toContain('data-edit="function"')
  })

  it('keeps the #town anchor, on the weekly email block', () => {
    expect(html).toMatch(/<div id="town"[^>]*data-testid="home-weekly"/)
  })
})

describe('the picture behind the question (#5532)', () => {
  const photo: NonNullable<Props['photo']> = {
    place_photo_id: 'photo-1', jurisdiction_id: 'testville_0100001', image_url: 'https://example.org/testville.jpg', credit_author: 'Test Photographer',
    license: 'CC BY 4.0', license_url: null, commons_page_url: 'https://example.org/file', source_property: null,
  }

  it('is the reader’s own town when we hold its photo, with that photo’s credit', () => {
    const html = draw({ town, photo })
    expect(html).toContain('src="https://example.org/testville.jpg"')
    expect(html).toContain('Test Photographer')
    expect(html).not.toContain('data-story-picture="city-hall"')
    expect(html).not.toContain('AI illustration')
  })

  it('is our own picture when the town has no photo', () => {
    expect(draw({ town, photo: null })).toContain('data-story-picture="city-hall"')
  })

  it('is neither while the photo is looked up, so one picture never replaces another in front of the reader', () => {
    const html = draw({ town, photo: undefined })
    expect(html).toContain('<div class="hh-pic" aria-hidden="true"></div>')
    expect(html).not.toContain('AI illustration')
  })
})

describe('the top of home with a town', () => {
  it('names the town on the button, which is the site’s own weekly email sign-up', () => {
    const html = draw({ town, place: { stateCode: 'AL', city: 'Testville' } })
    expect(html).toContain('data-signup="testville_0100001"')
    expect(html).toContain('>Get Testville’s weekly email</button>')
    expect(html).toContain('data-brief="true"')
    // Its edition is the weekly email tile's (HomeTiles.test.tsx).
    expect(html).toContain('data-edition-link="false"')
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
      expect(html).toContain('id="town"')
    }
  })

  it('holds the button’s room while a named town’s record loads, and lets it go once we know there is none', () => {
    const named = { stateCode: 'AL', name: 'Nowhere' }
    expect(draw({ town: named, recordPending: true })).toContain('class="hh-town-anchor hh-weekly-wait"')
    expect(draw({ town: named, record: null })).toContain('class="hh-town-anchor"')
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

  it('gives a way to look a town up by name under every answer: this box searches a typed name', () => {
    const phases = [
      { step: 'answer', answer: { kind: 'none' } },
      { step: 'failed' },
      { step: 'answer', answer: { kind: 'choose', zip: '00001', choices: [{ label: 'Testville, AL', loc: { state: 'AL', county: '', city: 'Testville' } }] } },
    ]
    for (const phase of phases) {
      finder.current = { ...finder.current, phase }
      expect(draw({ town: null })).toMatch(/<button type="button" class="hh-byname" data-testid="home-hero-by-name">Find your town by city or county<\/button>/)
    }
    finder.current = { ...finder.current, phase: { step: 'looking' } }
    expect(draw({ town: null })).not.toContain('data-testid="home-hero-by-name"')
  })

  it('says so when a ZIP is not found or the lookup failed, without telling the reader to type a name here', () => {
    finder.current = { ...finder.current, phase: { step: 'answer', answer: { kind: 'none' } } }
    const none = draw({ town: null })
    expect(none).toMatch(/role="alert"[^>]*>We couldn’t find ZIP code \./)
    expect(none).not.toContain('Try your city and state instead')
    finder.current = { ...finder.current, phase: { step: 'failed' } }
    expect(draw({ town: null })).toMatch(/role="alert"[^>]*>We couldn’t look that up right now\. Please try again\./)
  })

  it('names the ZIP that was not found', () => {
    expect(heroZipProblem({ step: 'answer', answer: { kind: 'none' } }, '99999')).toBe('We couldn’t find ZIP code 99999.')
    expect(heroZipProblem({ step: 'failed' }, '99999')).toBe('We couldn’t look that up right now. Please try again.')
    expect(heroZipProblem({ step: 'idle' }, '')).toBeNull()
    expect(heroZipProblem({ step: 'looking' }, '99999')).toBeNull()
    expect(heroZipProblem({ step: 'answer', answer: { kind: 'choose', choices: [] } }, '99999')).toBeNull()
  })
})

describe('what the box searches', () => {
  const q = (text: string) => new URLSearchParams(text)
  it('is the reader’s town, with a county’s number once its record has loaded', () => {
    expect(heroSearchPlace(q(''), null, town, null)).toEqual({ stateCode: 'AL', city: 'Testville', label: 'Testville, Alabama' })
    const county = { stateCode: 'AL', name: 'Test County' }
    expect(heroSearchPlace(q(''), null, county, { jurisdiction_type: 'county', county_geoid: '01001' })).toMatchObject({ countyFips: '01001' })
  })
  it('stays in the state the address names, as the header’s box did (filters carry over)', () => {
    expect(heroSearchPlace(q('state=AL'), null, null, null)).toEqual({ stateCode: 'AL', city: '', label: 'Alabama' })
  })
  it('stays in a saved state when no town is saved', () => {
    expect(heroSearchPlace(q(''), { state: 'GA', city: '', county: '' }, null, null)).toMatchObject({ stateCode: 'GA', city: '' })
  })
  it('is the whole country for National, and for a first visit', () => {
    expect(heroSearchPlace(q('scope=national'), { state: 'GA', city: 'Testville', county: '' }, null, null)).toEqual({})
    expect(heroSearchPlace(q(''), null, null, null)).toEqual({})
    expect(heroSearchPlace(q('state=ZZ'), null, null, null)).toEqual({})
  })
  it('reaches the box', () => {
    expect(draw({ town: null, place: heroSearchPlace(q('state=AL'), null, null, null) })).toContain('data-state="AL"')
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
