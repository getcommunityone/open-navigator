import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import QuestionMenu from './QuestionMenu'
import { questionWords, topicReadingKey, READING_WORDS } from '../home/readingKey'

// #2080: the Question menu as markup, and the key naming the question.
const PROPS = [
  { slug: 'homelessness-and-shelters.p1-continue-existing', label: 'keep funding existing shelters and services' },
  { slug: 'homelessness-and-shelters.p3-camping-rules', label: 'adopt or tighten rules on camping in public places' },
]

describe('QuestionMenu', () => {
  it('lists every question, labelled, with the current one selected', () => {
    const h = renderToStaticMarkup(<QuestionMenu propositions={PROPS} value={PROPS[1]!.slug} onChange={() => {}} />)
    expect(h).toContain('Question:')
    expect(h).toMatch(/<label[^>]*for="[^"]+-question"/)
    const opts = [...h.matchAll(/<option[^>]*>([^<]*)<\/option>/g)].map((m) => m[1])
    expect(opts).toEqual(['Keep funding existing shelters and services', 'Adopt or tighten rules on camping in public places'])
    expect(h).toMatch(new RegExp(`<option[^>]*value="${PROPS[1]!.slug.replace(/\./g, '\\.')}"[^>]*selected`))
  })
  it('is hidden for a topic with one question', () => {
    expect(renderToStaticMarkup(<QuestionMenu propositions={PROPS.slice(0, 1)} value={PROPS[0]!.slug} onChange={() => {}} />)).toBe('')
  })
})

describe('the key no longer repeats the question (#2080, #2518)', () => {
  it('for and against say only For and Against: the question is in the Question control', () => {
    const w = questionWords('adopt or tighten rules on camping in public places')
    expect(w.against).toBe('Against')
    expect(w.for).toBe('For')
    expect(questionWords('adopt a limit', true).against).toContain('teal is always the side that protects residents')
    const byKey = Object.fromEntries(topicReadingKey({ question: 'adopt a limit' }).map((i) => [i.key, i.label]))
    expect(byKey.against).toBe('Against')
    expect(byKey.for).toBe('For')
  })
  it('falls back to the plain words without a question', () => {
    expect(questionWords(null)).toEqual({ against: READING_WORDS.against, for: READING_WORDS.for })
    expect(questionWords('  ')).toEqual({ against: READING_WORDS.against, for: READING_WORDS.for })
  })
})

describe('the map subtitle names the question (#2080)', () => {
  it('says what teal and red mean for that question', async () => {
    const { questionCaption } = await import('../home/readingKey')
    expect(questionCaption('clear or close a specific encampment')).toBe('Teal = for, red = against: Clear or close a specific encampment')
    expect(questionCaption('clear or close a specific encampment', true)).toBe('Teal = against, red = for: Clear or close a specific encampment (teal is always the side that protects residents)')
    expect(questionCaption(null)).toBeNull()
  })
})
