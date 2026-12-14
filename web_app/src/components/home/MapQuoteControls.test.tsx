import { renderToStaticMarkup } from 'react-dom/server'
import { createRef } from 'react'
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import MapQuoteControls, { CARD_GAP, cardKey, cardPosition, cardSide, cardSideLabel, pointerCardReading, pointInWrap, popupMinX, quoteCardSide, type CardSide } from './MapQuoteControls'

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

  it('pins the popup close button top right while the popup scrolls, clear of the first row (#3508)', () => {
    const css = readFileSync(new URL('../stance/QuoteCard.css', import.meta.url), 'utf8')
    const rule = (sel: string) => {
      const i = css.indexOf(`${sel} {`)
      expect(i, sel).toBeGreaterThan(-1)
      return css.slice(i, css.indexOf('}', i))
    }
    const close = rule('.map-quote-controls--meeting .map-quote-close')
    expect(close).toMatch(/position: sticky/)
    expect(close).toMatch(/top: 0/)
    expect(close).toMatch(/background: #fff/)
    expect(close).toMatch(/width: 28px/)
    expect(rule('.map-quote-controls--meeting .map-quote-close + *')).toMatch(/margin-right: 36px/)
    expect(rule('.map-quote-controls--meeting .map-quote-close + .map-meeting-card')).toMatch(/margin-top: 32px/)
  })

  it('leaves no blank band under the drill bar (#3523)', () => {
    const css = readFileSync(new URL('../stance/QuoteCard.css', import.meta.url), 'utf8')
    const i = css.indexOf('.map-quote-controls--meeting .map-meeting-card {')
    expect(i).toBeGreaterThan(-1)
    expect(css.slice(i, css.indexOf('}', i))).toMatch(/margin-top: 0;/)
  })

  it('keys a close on the place and its resting point, so another place shows the card again', () => {
    expect(cardKey('Texas', { x: 10, y: 10 })).toBe(cardKey('Texas', { x: 10, y: 10 }))
    expect(cardKey('Texas', { x: 10, y: 10 })).not.toBe(cardKey('Oklahoma', { x: 40, y: 12 }))
    expect(cardKey('Texas', { x: 10, y: 10 })).not.toBe(cardKey('Texas', { x: 30, y: 10 }))
  })
})

// #3295: the card names the side of the quote shown, only when the record gives a for or against.
describe('the side chip', () => {
  const card = (p: { side?: CardSide | null; sideSource?: 'speaker' | 'meeting'; total?: number; showSound?: boolean; noun?: 'quote' | 'vote' }) =>
    renderToStaticMarkup(
      <MapQuoteControls
        wrapRef={createRef<HTMLDivElement>()}
        anchor={{ x: 10, y: 10 }}
        step={0}
        total={p.total ?? 3}
        onStep={() => {}}
        sound={false}
        onSound={() => {}}
        showSound={p.showSound ?? false}
        placeName="Jefferson County"
        noun={p.noun}
        side={p.side}
        sideSource={p.sideSource}
        onHold={() => {}}
      />,
    )

  it('keeps only a recorded for or against', () => {
    expect(cardSide('for')).toBe('for')
    expect(cardSide('against')).toBe('against')
    for (const v of ['question', 'neutral', 'split', 'silent', null, undefined, '']) expect(cardSide(v)).toBeNull()
  })

  it("uses a speaker's side, and the meeting's stance only when there is no speaker side", () => {
    expect(quoteCardSide('against', 'for')).toEqual({ side: 'against', source: 'speaker' })
    expect(quoteCardSide('question', 'for')).toEqual({ side: null, source: 'speaker' })
    expect(quoteCardSide(null, 'for')).toEqual({ side: 'for', source: 'meeting' })
    expect(quoteCardSide(undefined, 'split')).toEqual({ side: null, source: 'meeting' })
  })

  it('words a speaker and a meeting passage differently', () => {
    expect(cardSideLabel('for')).toBe('Spoke for')
    expect(cardSideLabel('against', 'speaker')).toBe('Spoke against')
    expect(cardSideLabel('for', 'meeting')).toBe('Public for')
    expect(cardSideLabel('against', 'meeting')).toBe('Public against')
  })

  it('shows the speaker side chip with the stance colours', () => {
    const h = card({ side: 'against' })
    expect(h).toContain('data-map-quote-side="against"')
    expect(h).toContain('Spoke against')
    expect(h).toMatch(/data-map-quote-side="against" style="background:[^"]+;color:/)
  })

  it('shows the public stance chip for a meeting passage', () => {
    const h = card({ side: 'for', sideSource: 'meeting' })
    expect(h).toContain('data-map-quote-side="for"')
    expect(h).toContain('Public for')
  })

  it('shows no chip without a side, and none on votes', () => {
    expect(card({ side: null })).not.toContain('data-map-quote-side')
    expect(card({})).not.toContain('data-map-quote-side')
    expect(card({ side: 'for', noun: 'vote' })).not.toContain('data-map-quote-side')
  })

  it('shows the card for a single quote when it has a side', () => {
    expect(card({ side: 'against', total: 1 })).toContain('Spoke against')
    expect(card({ side: null, total: 1 })).toBe('')
  })
})

// #3308: every county with a meeting on the topic shows the pointer card with its plain reading, quotes or not.
describe('pointer card for a county with no quotes', () => {
  const county = (placeName: string, reading: string | null) =>
    renderToStaticMarkup(
      <MapQuoteControls wrapRef={createRef<HTMLDivElement>()} anchor={{ x: 10, y: 10 }} step={0} total={0} onStep={() => {}} sound={false} onSound={() => {}} showSound={false} placeName={placeName} onHold={() => {}} reading={reading} />,
    )
  const line = '6 of 76 meetings were on data centers; the public took no side here.'

  it('shows the name and the reading, with a close button and no Previous, Next or Sound', () => {
    const h = county('Chilton County', pointerCardReading(6, line))
    expect(h).toContain('Chilton County')
    expect(h).toContain(line)
    expect(h).toContain('data-map-quote-close')
    expect(h).not.toContain('Previous')
    expect(h).not.toContain('Sound')
  })

  it('draws no card for a county with no meetings, or with no reading', () => {
    expect(pointerCardReading(0, line)).toBeNull()
    expect(pointerCardReading(3, null)).toBeNull()
    expect(county('Greene County', pointerCardReading(0, line))).toBe('')
  })

  it('a close for one county does not close the next one', () => {
    const a = { x: 10, y: 10 }
    expect(cardKey('Chilton County', a)).not.toBe(cardKey('Calhoun County', a))
    expect(cardKey('Chilton County', a)).not.toBe(cardKey('Chilton County', { x: 80, y: 40 }))
  })
})

describe('popupMinX (#3519)', () => {
  it('keeps the popup in the map column when it fits there', () => {
    expect(popupMinX({ minX: 8, maxX: 1432 }, 660, 540)).toBe(660)
  })
  it('falls back to the screen edge when the map column is too narrow', () => {
    expect(popupMinX({ minX: 8, maxX: 1000 }, 660, 540)).toBe(8)
  })
})
