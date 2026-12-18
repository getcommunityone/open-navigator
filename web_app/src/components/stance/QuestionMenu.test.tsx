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
    // #2592: All questions first, where every question has a colour direction.
    expect(opts).toEqual(['All questions', 'Keep funding existing shelters and services', 'Adopt or tighten rules on camping in public places'])
    expect(h).toMatch(new RegExp(`<option[^>]*value="${PROPS[1]!.slug.replace(/\./g, '\\.')}"[^>]*selected`))
  })
  it('opens on All questions (#2592) and keeps a chosen question', () => {
    const h = renderToStaticMarkup(<QuestionMenu propositions={PROPS} value="all" onChange={() => {}} />)
    expect(h).toMatch(/<option[^>]*value="all"[^>]*selected[^>]*>All questions<\/option>/)
    // No value yet: the first option, All questions.
    expect(renderToStaticMarkup(<QuestionMenu propositions={PROPS} value={null} onChange={() => {}} />)).toMatch(/value="all"[^>]*selected/)
  })
  it('offers no All questions where a question has no colour direction (nothing merged on a guess)', () => {
    const bike = [
      { slug: 'bike-lanes.p1-add-lane', label: 'add a bike lane' },
      { slug: 'bike-lanes.p2-remove-lane', label: 'remove a bike lane' },
    ]
    const h = renderToStaticMarkup(<QuestionMenu propositions={bike} value={bike[0]!.slug} onChange={() => {}} />)
    expect(h).not.toContain('All questions')
  })
  it('offers All questions when asked to (#3077: the reads count meetings under it and never colour it)', () => {
    const bike = [
      { slug: 'bike-lanes.p1-add-lane', label: 'add a bike lane' },
      { slug: 'bike-lanes.p2-remove-lane', label: 'remove a bike lane' },
    ]
    const h = renderToStaticMarkup(<QuestionMenu propositions={bike} value="all" onChange={() => {}} withAll />)
    expect(h).toMatch(/<option[^>]*value="all"[^>]*selected[^>]*>All questions<\/option>/)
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
    expect(questionWords('adopt a limit', true).against).toContain('green is always the side that protects residents')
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
    expect(questionCaption('clear or close a specific encampment')).toBe('Green = for, red = against: Clear or close a specific encampment')
    expect(questionCaption('clear or close a specific encampment', true)).toBe('Green = against, red = for: Clear or close a specific encampment (green is always the side that protects residents)')
    expect(questionCaption(null)).toBeNull()
  })
})

describe('All questions key words (#2592)', () => {
  it('say what teal and red backed across the topic, never for or against one question', async () => {
    const { colourWordsFor } = await import('../../utils/allQuestionsWords')
    const dc = [{ slug: 'data-centers.p1-approve-project' }, { slug: 'data-centers.p3-mitigation' }]
    const words = colourWordsFor('all', dc)
    expect(words).toEqual({ teal: 'Backed data center projects or sites', red: 'Opposed them or asked for conditions', tealShort: 'backed', redShort: 'opposed or conditions' })
    expect(colourWordsFor('data-centers.p1-approve-project', dc)).toBeNull()
    const byKey = Object.fromEntries(topicReadingKey({ colourWords: words }).map((i) => [i.key, i]))
    expect(byKey.for!.label).toBe('Backed data center projects or sites')
    expect(byKey.against!.label).toBe('Opposed them or asked for conditions')
    // Teal first, as on every map; All questions is already merged to colour, so it is never inverted.
    expect(topicReadingKey({ colourWords: words })[0]!.key).toBe('for')
  })
  it('have plain fixed words for the five v4 map topics', async () => {
    const { ALL_QUESTIONS_WORDS } = await import('../../utils/allQuestionsWords')
    for (const t of ['homelessness-and-shelters', 'homeless-encampments', 'data-centers', 'license-plate-readers', 'short-term-rentals', 'traffic-safety']) {
      expect(ALL_QUESTIONS_WORDS[t]?.teal).toBeTruthy()
      expect(ALL_QUESTIONS_WORDS[t]?.red).toBeTruthy()
    }
  })
})
