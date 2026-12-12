import { renderToStaticMarkup } from 'react-dom/server'
import { createRef } from 'react'
import { describe, expect, it } from 'vitest'
import MapQuoteControls, { CARD_GAP, cardKey, cardPosition, pointInWrap } from './MapQuoteControls'

// #3197, #3221: the quote card's Previous / Next / sound controls and the drill line are one hover card beside the pointer.
describe('cardPosition', () => {
  const frame = { width: 800, height: 500 }
  const card = { width: 200, height: 70 }

  it('sits right of and below the pointer', () => {
    expect(cardPosition({ x: 300, y: 100 }, frame, card)).toEqual({ left: 300 + CARD_GAP, top: 100 + CARD_GAP, flipX: false, flipY: false })
  })

  it('flips to the left of the pointer near the right edge', () => {
    const p = cardPosition({ x: 700, y: 100 }, frame, card)
    expect(p.flipX).toBe(true)
    expect(p.left).toBe(700 - CARD_GAP - 200)
  })

  it('flips above the pointer near the bottom edge', () => {
    const p = cardPosition({ x: 300, y: 450 }, frame, card)
    expect(p.flipY).toBe(true)
    expect(p.top).toBe(450 - CARD_GAP - 70)
  })

  it('stays inside the frame when there is no room either way', () => {
    const tiny = { width: 150, height: 60 }
    const p = cardPosition({ x: 75, y: 30 }, tiny, card)
    expect(p.left).toBeGreaterThanOrEqual(0)
    expect(p.top).toBe(0)
  })
})

describe('pointInWrap', () => {
  it('gives the pointer relative to the wrapper', () => {
    const wrap = { getBoundingClientRect: () => ({ left: 100, top: 200 }) } as unknown as HTMLElement
    expect(pointInWrap(wrap, 130, 260)).toEqual({ x: 30, y: 60 })
  })
})

describe('MapQuoteControls', () => {
  const pill = (p: { step: number; total: number; sound?: boolean; showSound: boolean; drillLabel?: string | null; noun?: 'quote' | 'vote' }) =>
    renderToStaticMarkup(
      <MapQuoteControls
        wrapRef={createRef<HTMLDivElement>()}
        anchor={{ x: 10, y: 10 }}
        drillLabel={p.drillLabel ?? null}
        noun={p.noun}
        step={p.step}
        total={p.total}
        onStep={() => {}}
        sound={p.sound ?? false}
        onSound={() => {}}
        showSound={p.showSound}
        placeName="Texas"
        onHold={() => {}}
      />,
    )

  it('says which quote it is and names the place for screen readers', () => {
    const h = pill({ step: 1, total: 3, showSound: true })
    expect(h.replace(/<!-- -->/g, '')).toMatch(/>\s*2 of 3 quotes\s*</)
    expect(h).toContain('aria-label="Quotes from Texas"')
    expect(h).toContain('aria-label="Show the previous quote from Texas"')
    expect(h).toContain('aria-label="Show the next quote from Texas"')
    expect(h).toContain('title="Show the previous quote from Texas"')
    expect(h).toContain('title="Show the next quote from Texas"')
  })

  it('disables Next on the last quote and Previous on the first', () => {
    const last = pill({ step: 2, total: 3, showSound: false })
    expect(last).toMatch(/disabled=""[^>]*aria-label="Show the next quote from Texas"/)
    expect(last).not.toMatch(/disabled=""[^>]*aria-label="Show the previous quote from Texas"/)
    expect(pill({ step: 0, total: 3, showSound: false })).toMatch(/disabled=""[^>]*aria-label="Show the previous quote from Texas"/)
  })

  it('shows the sound state, and only the sound button for a single quote', () => {
    const h = pill({ step: 0, total: 1, sound: true, showSound: true })
    expect(h).toContain('aria-pressed="true"')
    expect(h).toContain('Turn sound off')
    expect(h).not.toContain('Next ▶')
  })

  it('draws nothing for one quote with no recording playing', () => {
    expect(pill({ step: 0, total: 1, showSound: false })).toBe('')
  })

  it('says what each button does in words, with sound as words next to the icon', () => {
    const h = pill({ step: 1, total: 3, showSound: true }).replace(/<!-- -->/g, '')
    expect(h).toContain('◀ Previous')
    expect(h).toContain('Next ▶')
    expect(h).toContain('2 of 3 quotes')
    expect(h).toContain('🔇 Sound off')
    expect(h).toContain('title="Turn sound on"')
    expect(pill({ step: 0, total: 2, sound: true, showSound: true })).toContain('🔊 Sound on')
  })

  it('names votes when it steps through votes', () => {
    const h = pill({ step: 0, total: 2, showSound: false, noun: 'vote' }).replace(/<!-- -->/g, '')
    expect(h).toContain('1 of 2 votes')
    expect(h).toContain('title="Show the next vote from Texas"')
  })

  it('merges the national map drill line into the same card, and a drilled card has none', () => {
    const national = pill({ step: 0, total: 2, showSound: false, drillLabel: 'Texas · Click to drill down' })
    expect(national).toContain('Texas · Click to drill down')
    expect(national).toContain('data-hover-drill-cue')
    expect((national.match(/data-map-quote-controls/g) ?? []).length).toBe(1)
    expect(national).toContain('Next ▶')
    expect(pill({ step: 0, total: 2, showSound: false })).not.toContain('drill')
  })

  it('keeps the drill line alone when the state has no quotes to step through', () => {
    const h = pill({ step: 0, total: 0, showSound: false, drillLabel: 'Texas · Click to drill down' })
    expect(h).toContain('Click to drill down')
    expect(h).not.toContain('Previous')
  })
})

describe('close button (#3269)', () => {
  const card = () =>
    renderToStaticMarkup(
      <MapQuoteControls
        wrapRef={createRef<HTMLDivElement>()}
        anchor={{ x: 10, y: 10 }}
        drillLabel="Texas · Click to drill down"
        step={0}
        total={3}
        onStep={() => {}}
        sound={false}
        onSound={() => {}}
        showSound
        placeName="Texas"
        onHold={() => {}}
      />,
    )

  it('puts a labelled close button first in the card, so it sits top right', () => {
    const html = card()
    expect(html).toContain('data-map-quote-close')
    expect(html).toContain('aria-label="Close"')
    expect(html.indexOf('data-map-quote-close')).toBeLessThan(html.indexOf('data-hover-drill-cue'))
  })

  it('keys a close on the place and its resting point, so another place shows the card again', () => {
    expect(cardKey('Texas', { x: 10, y: 10 })).toBe(cardKey('Texas', { x: 10, y: 10 }))
    expect(cardKey('Texas', { x: 10, y: 10 })).not.toBe(cardKey('Oklahoma', { x: 40, y: 12 }))
    expect(cardKey('Texas', { x: 10, y: 10 })).not.toBe(cardKey('Texas', { x: 30, y: 10 }))
  })
})
