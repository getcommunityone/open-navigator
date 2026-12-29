// @vitest-environment node
// The band at the top of home (#5484): the question, one search box and the town's weekly email. Every place is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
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

import HomeHero, { HERO_SEARCH_WORDS, heroSearchPlace, heroZipProblem, possessive, sampleQuery, weeklyPlaceId, weeklySample, WEEKLY_NO_TOWN } from './HomeHero'

type Props = Parameters<typeof HomeHero>[0]
/** `editions`: how many weekly editions the town's list holds, already loaded; undefined while it loads. */
const draw = (props: Props, editions?: number, sample?: unknown) => {
  // A load that ended in an error: no answer, and no longer on its way. (retryOnMount is off for that case only, or this
  // one-pass render would show the retry a browser starts on a later visit, not the failure.)
  const failed = sample === 'failed'
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, retryOnMount: !failed } } })
  if (failed) {
    qc.getQueryCache().build(qc, { queryKey: ['editions', 'sample'] }).setState({ status: 'error', error: new Error('down'), fetchStatus: 'idle' })
  } else if (sample !== undefined) qc.setQueryData(['editions', 'sample'], sample)
  if (editions !== undefined) {
    for (const id of ['testville_0100001', 'testtown_0100002']) {
      qc.setQueryData(['editions', 'list', id], { editions: Array.from({ length: editions }, (_, i) => ({ week_start: `2026-12-0${i + 1}` })) })
    }
  }
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <HomeHero {...props} />
      </MemoryRouter>
    </QueryClientProvider>,
  ).replace(/<style>[\s\S]*?<\/style>/, '')
}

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
    expect(html).toContain('To get the email, choose your town first. One a week, on Mondays.')
    expect(html).not.toContain('data-signup=')
    expect(html).not.toContain('type="email"')
    expect(html).not.toContain('data-testid="home-weekly-edition"')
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

describe('"See a sample" beside the weekly email button (#5489)', () => {
  // A stand-in for the API's answer: a test place, not a served one.
  const answer = { jurisdiction_id: 'testville_0100001', display_name: 'Testville, Alabama', week_start: '2026-12-07', week_end: '2026-12-13', reason: null }
  const none = { jurisdiction_id: null, display_name: null, week_start: null, week_end: null, reason: 'no editions yet' }

  it('opens that edition’s own page and names the place it is from', () => {
    const html = draw({ town: null }, undefined, answer)
    expect(html).toMatch(/<a[^>]*href="\/this-week\/testville_0100001\/2026-12-07"[^>]*>See a sample: Testville, Alabama<\/a>/)
    expect(html).toContain('data-testid="home-weekly-sample"')
    // After the button, before the note: the button stays the first action.
    expect(html.indexOf('home-weekly-pick-town')).toBeLessThan(html.indexOf('home-weekly-sample'))
    expect(html.indexOf('home-weekly-sample')).toBeLessThan(html.indexOf('To get the email, choose your town first.'))
  })

  it('is not drawn when we hold no edition, or when the load failed: no link and no held room', () => {
    for (const html of [draw({ town: null }, undefined, none), draw({ town: null }, undefined, 'failed')]) {
      expect(html).not.toContain('home-weekly-sample')
      expect(html).not.toContain('See a sample')
    }
  })

  it('holds the link’s room while the answer loads, hidden from a screen reader, so nothing jumps when it arrives', () => {
    const html = draw({ town: null })
    expect(html).toMatch(/<span class="hh-sample hh-sample-wait" aria-hidden="true" data-testid="home-weekly-sample-wait"><\/span>/)
    expect(html).not.toContain('See a sample')
    expect(html).not.toContain('data-testid="home-weekly-sample"')
  })

  it('is asked for only when no town is chosen', () => {
    expect(sampleQuery(null).enabled).toBe(true)
    expect(sampleQuery(town).enabled).toBe(false)
    expect(sampleQuery(null).queryKey).toEqual(['editions', 'sample'])
  })

  it('says the note is about the email, so it is not read as being about the sample', () => {
    expect(draw({ town: null }, undefined, answer)).toContain('To get the email, choose your town first. One a week, on Mondays.')
  })

  it('is not drawn for a reader with a town: they get their own town’s edition', () => {
    const html = draw({ town }, 2, answer)
    expect(html).not.toContain('home-weekly-sample')
    expect(draw({ town }, 2)).not.toContain('home-weekly-sample-wait')
    expect(html).toContain('data-testid="home-weekly-edition"')
  })

  it('needs a place and a week: half an answer is no link', () => {
    expect(weeklySample(undefined)).toBeNull()
    expect(weeklySample(none)).toBeNull()
    expect(weeklySample({ ...answer, week_start: null })).toBeNull()
    expect(weeklySample({ ...answer, jurisdiction_id: null })).toBeNull()
  })

  it('says only "See a sample" when the record has no name for the place', () => {
    expect(weeklySample({ ...answer, display_name: null })).toEqual({ to: '/this-week/testville_0100001/2026-12-07', label: 'See a sample' })
    expect(weeklySample(answer)).toEqual({ to: '/this-week/testville_0100001/2026-12-07', label: 'See a sample: Testville, Alabama' })
  })
})

describe('the top of home with a town', () => {
  it('names the town on the button, which is the site’s own weekly email sign-up, and links its edition', () => {
    const html = draw({ town, place: { stateCode: 'AL', city: 'Testville' } }, 3)
    expect(html).toContain('data-signup="testville_0100001"')
    expect(html).toContain('>Get Testville’s weekly email</button>')
    expect(html).toContain('data-brief="true"')
    expect(html).toContain('data-edition-link="false"')
    expect(html).toMatch(/<a[^>]*data-testid="home-weekly-edition"[^>]*href="\/this-week\/testville_0100001"|<a[^>]*href="\/this-week\/testville_0100001"[^>]*data-testid="home-weekly-edition"/)
    expect(html).not.toContain('data-testid="home-weekly-pick-town"')
    expect(html).not.toContain('type="email"')
    expect(html).toContain('data-city="Testville"')
  })

  it('links the edition only for a town that has one: none while the list loads, none for an empty list', () => {
    expect(draw({ town })).not.toContain('data-testid="home-weekly-edition"')
    expect(draw({ town }, 0)).not.toContain('data-testid="home-weekly-edition"')
    expect(draw({ town }, 1)).toContain('data-testid="home-weekly-edition"')
    // The sign-up doesn't wait for the list.
    expect(draw({ town })).toContain('data-signup="testville_0100001"')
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
