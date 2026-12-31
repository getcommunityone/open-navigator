// Captions that light up each word (#5749). Every line here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { CaptionLine } from './ClipCaptions'
import { captionPhrases, phraseAt, LEFT_OUT } from './clipWords'
import { readPlayerSecond } from './useClipPlayer'

const cue = (start: number, text: string) => ({ start, text })
const text = (cues: { start: number; text: string }[]) => captionPhrases(cues, 10, 50).map((p) => p.words.map((w) => w.text).join(' '))

describe('the words of a clip, a few at a time', () => {
  const cues = [cue(9, 'before'), cue(10, 'the next item is'), cue(12, 'the bridge repair on Main'), cue(50, 'after it')]
  it('are short phrases in order, and only the clip’s', () => {
    expect(text(cues)).toEqual(['the next item is', 'the bridge repair', 'on Main'])
    for (const p of text([cue(10, 'consideration of an extraordinarily complicated intergovernmental agreement')])) expect(p.length <= 18 || !p.includes(' ')).toBe(true)
  })
  it('share the time of their caption, one word after another', () => {
    const words = captionPhrases(cues, 10, 50).flatMap((p) => p.words)
    expect(words[0]!.start).toBe(10)
    words.forEach((w, i) => {
      expect(w.end).toBeGreaterThan(w.start)
      if (i) expect(w.start).toBeGreaterThanOrEqual(words[i - 1]!.end - 1e-6)
    })
    expect(words.find((w) => w.text === 'bridge')!.start).toBeGreaterThan(12)
  })
  it('leave out what Details leaves out: names, addresses and anything about a child', () => {
    const shown = text([cue(10, 'hello'), cue(12, 'good evening my name is'), cue(14, 'Jane Example'), cue(16, 'thank you'), cue(18, 'I support the repair')]).join(' ')
    expect(shown).toBe('Left out for privacy thank you I support the repair')
    expect(text([cue(10, 'my daughter Ann walks there')])).toEqual([])
  })
  it('leave out an address asked for before the clip began', () => {
    expect(text([cue(8, 'please state your name and address'), cue(11, 'sure it is Example Place')])).toEqual(['Left out for privacy'])
  })
  it('say so for as long as a line is left out, so the place never looks broken (#5837)', () => {
    const phrases = captionPhrases([cue(10, 'the next item'), cue(11, 'is open'), cue(12, 'my name is Jane Example'), cue(15, 'of the board'), cue(18, 'thank you all'), cue(21, 'good night')], 10, 50)
    expect(phrases.filter((p) => p.words[0]!.text === LEFT_OUT)).toEqual([{ start: 11, end: 18, words: [{ text: LEFT_OUT, start: 11, end: 18 }] }])
    phrases.slice(1).forEach((p, i) => expect(p.start).toBeCloseTo(phrases[i]!.end, 5))
  })
  it('take “Applicant” for a part in the meeting, and a real name still for a person (#5837)', () => {
    expect(text([cue(10, 'University Commercial Applicant is'), cue(12, 'requesting a change')]).join(' ')).toBe('University Commercial Applicant is requesting a change')
    expect(text([cue(10, 'Jane Example is requesting'), cue(12, 'a change'), cue(14, 'thank you')]).join(' ')).not.toMatch(/Jane|Example/)
  })
  it('put right the planning words captions get wrong, and never split a removed address (#5837)', () => {
    expect(text([cue(10, 'to reszone for a multif family building')]).join(' ')).toBe('to rezone for a multifamily building')
    expect(text([cue(10, 'located at 12,(address removed) from UC')]).join(' ')).toBe('located at [address] from UC')
  })
  it('are said once when captions roll, and not in capitals', () => {
    expect(text([cue(10, 'THE NEXT ITEM'), cue(10.01, 'THE NEXT ITEM IS THE BRIDGE')]).join(' ')).toBe('The next item is the bridge')
  })
})

describe('the word that is lit', () => {
  const phrases = captionPhrases([cue(10, 'the next item'), cue(30, 'thank you')], 10, 50)
  it('is the one being said, and none in a silence', () => {
    expect(phraseAt(phrases, 10)?.word).toBe(0)
    expect(phraseAt(phrases, phrases[0]!.words[2]!.start + 0.01)?.word).toBe(2)
    expect(phraseAt(phrases, 20)).toBeNull()
    expect(phraseAt(phrases, 30.1)?.phrase.words[0]!.text).toBe('thank')
  })
  it('is the only one marked, and screen readers skip the line', () => {
    const html = renderToStaticMarkup(<CaptionLine phrase={phrases[0]!} word={1} />)
    expect(html.match(/data-lit/g)).toHaveLength(1)
    expect(html).toMatch(/data-lit="true">next</)
    expect(html).toContain('aria-hidden="true"')
  })
})

it('reads the second from the player’s messages, and nothing from others', () => {
  expect(readPlayerSecond(JSON.stringify({ event: 'infoDelivery', info: { currentTime: 12.5 } }))).toBe(12.5)
  for (const other of [JSON.stringify({ event: 'onStateChange', info: 1 }), JSON.stringify({ event: 'onReady', info: null }), 'not json', 'null', { info: 1 }]) expect(readPlayerSecond(other)).toBeNull()
})
