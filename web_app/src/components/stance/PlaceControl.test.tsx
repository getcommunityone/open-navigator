import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import PlaceControl, { PlaceChoices } from './PlaceControl'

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
  it('keeps its div wrapper and "Your place" button', () => {
    const html = renderToStaticMarkup(
      <PlaceControl stateCode="AL" city={null} open={false} onOpenChange={noop} onApply={noop} />,
    )
    expect(html).toMatch(/^<div class="stance-place"/)
    expect(html).toContain('>Your place</button>')
    expect(html).not.toContain('aria-describedby')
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
