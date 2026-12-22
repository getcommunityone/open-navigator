import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import type { LocationData } from '../../contexts/LocationContext'
import PlaceControl, { PlaceChoices, placeButton } from './PlaceControl'

// The saved site-wide place, set per test (#4562); null = none saved.
const savedPlace = vi.hoisted(() => ({ current: null as unknown }))
vi.mock('../../contexts/LocationContext', () => ({ useSavedLocation: () => savedPlace.current }))

// #1216: the blank variant sits inside a heading (story SentenceHeading h1, home hero h1). A <div> is not phrasing
// content, so it was invalid there, and the blank's aria-label ("Place, Alabama") became part of the heading's name.
const noop = () => {}

function blankInHeading(display = 'Alabama'): string {
  return renderToStaticMarkup(
    <h1>
      What did <PlaceControl variant="blank" display={display} stateCode="AL" city={null} open={false} onOpenChange={noop} onApply={noop} /> say?
    </h1>,
  )
}

/**
 * The text a screen reader would take for the heading's name from this markup: visible text, without elements marked
 * aria-hidden or hidden, and with a button's aria-label in place of its text. Written for this component's static
 * markup (the tests run without a DOM); not a full accessible-name computation.
 */
function headingName(html: string): string {
  return html
    .replace(/<span[^>]*\s(?:aria-hidden="true"|hidden="")[^>]*>[^<]*<\/span>/g, '')
    .replace(/<button[^>]*\saria-label="([^"]*)"[^>]*>[\s\S]*?<\/button>/g, '$1')
    .replace(/<[^>]+>/g, '')
    .replace(/\s+/g, ' ')
    .trim()
}

/** The opening tag of the element with ``selector``-like class, as a map of its attributes. */
function attrsOf(html: string, tag: string, cls: string): Record<string, string> {
  const m = new RegExp(`<${tag}\\b[^>]*class="${cls}"[^>]*>`).exec(html)
  expect(m, `no <${tag} class="${cls}">`).toBeTruthy()
  return Object.fromEntries(Array.from(m![0].matchAll(/([a-z-]+)="([^"]*)"/g), (a) => [a[1], a[2]]))
}

describe('PlaceControl blank variant inside a heading (#1216)', () => {
  it('wraps the blank in a span, so the heading holds phrasing content only', () => {
    const html = blankInHeading()
    expect(html).toContain('<span class="stance-place is-blank"')
    expect(html).not.toMatch(/<div\b/)
  })

  it('the heading reads as the sentence, with no "Place," prefix', () => {
    const html = blankInHeading()
    expect(html).not.toContain('aria-label="Place,')
    expect(headingName(html)).toBe('What did Alabama say?')
  })

  it('the blank still says what it does: a dialog button with a hidden hint', () => {
    const html = blankInHeading()
    const button = attrsOf(html, 'button', 'stance-blank')
    expect(button['aria-haspopup']).toBe('dialog')
    expect(button['aria-expanded']).toBe('false')
    const hintId = button['aria-describedby']
    expect(hintId).toBeTruthy()
    const hint = new RegExp(`<span id="${hintId}" hidden="">([^<]*)</span>`).exec(html)
    expect(hint?.[1]).toBe('Choose a place')
  })
})

describe('PlaceControl button variant', () => {
  it('keeps its div wrapper; with no saved town it reads "Choose your town"', () => {
    const html = renderToStaticMarkup(
      <PlaceControl stateCode="AL" city={null} open={false} onOpenChange={noop} onApply={noop} />,
    )
    expect(html).toMatch(/^<div class="stance-place"/)
    expect(html).toContain('>Choose your town</button>')
    expect(html).toContain('aria-haspopup="dialog"')
    expect(html).not.toContain('aria-describedby')
  })
})

// #4562: a saved town is never asked for again.
describe('placeButton', () => {
  it('the button names the saved town and is a plain button, not a dialog opener', () => {
    savedPlace.current = { state: 'TN', county: 'Sullivan', city: 'Kingsport' }
    try {
      const html = renderToStaticMarkup(
        <PlaceControl stateCode={undefined} city={null} open={false} onOpenChange={noop} onApply={noop} />,
      )
      expect(html).toContain('>Kingsport, TN</button>')
      expect(html).not.toContain('aria-haspopup')
    } finally {
      savedPlace.current = null
    }
  })
  const kingsport = { state: 'TN', county: 'Sullivan', city: 'Kingsport' } as LocationData
  it('names a saved town the page is not showing, and applies it in one click', () => {
    expect(placeButton(kingsport, undefined, null)).toEqual({ label: 'Kingsport, TN', apply: { stateCode: 'TN', city: 'Kingsport' } })
    expect(placeButton(kingsport, 'AL', 'Tuscaloosa').label).toBe('Kingsport, TN')
    expect(placeButton(kingsport, 'TN', null).label).toBe('Kingsport, TN')
  })
  it('reads "Change town" on the saved town, and opens the picker', () => {
    expect(placeButton(kingsport, 'TN', 'kingsport')).toEqual({ label: 'Change town', apply: null })
  })
  it('reads "Choose your town" with none saved', () => {
    expect(placeButton(null, undefined, null)).toEqual({ label: 'Choose your town', apply: null })
  })
  it('a saved state or county switches the page to the state', () => {
    const county = { state: 'AL', county: 'Jefferson', city: '', granularity: 'county' } as LocationData
    expect(placeButton(county, undefined, null)).toEqual({ label: 'Alabama', apply: { stateCode: 'AL', city: null } })
    expect(placeButton(county, 'AL', null).label).toBe('Change town')
  })
})

// #2820: one way to pick a whole state. The state list replaces the "All of [state]" button and sits in its place.
function choices(city: string | null, canLocate = true): string {
  return renderToStaticMarkup(
    <PlaceChoices stateCode="AL" city={city} blank selectId="s" canLocate={canLocate} locating={false} onChoose={noop} onUseMyLocation={noop} />,
  )
}

describe('PlaceChoices (#2820)', () => {
  it('shows the United States, the state list, then Use my location, in that order', () => {
    const html = choices(null)
    const us = html.indexOf('The United States')
    const list = html.indexOf('<select')
    const locate = html.indexOf('Use my location')
    expect(us).toBeGreaterThan(-1)
    expect(list).toBeGreaterThan(us)
    expect(locate).toBeGreaterThan(list)
  })

  it('has no All of [state] button and no "Or pick a state" heading', () => {
    const html = choices(null)
    expect(html).not.toMatch(/<button[^>]*>All of /)
    expect(html).not.toContain('Or pick a state')
  })

  it('names the state list and selects the state when no city is chosen', () => {
    const html = choices(null)
    expect(attrsOf(html, 'select', 'folio-select stance-dialog-input')['aria-label']).toBe('State')
    expect(html).toMatch(/<option value="AL" selected="">Alabama<\/option>/)
  })

  it('with a city chosen, the state entry reads All of [state], so one pick widens to the state', () => {
    const html = choices('Tuscaloosa')
    expect(html).toContain('<option value="AL">All of Alabama</option>')
    expect(html).toMatch(/<option value="" selected="">Pick a state<\/option>/)
  })

  it('leaves out Use my location where the browser has no geolocation', () => {
    expect(choices(null, false)).not.toContain('Use my location')
  })
})
