import { expect, it } from 'vitest'
import { ALL_ORDER, grouped, inAllOrder, namesAPlace, RESULT_GROUPS } from './resultGroups'

it('puts each kind of result in exactly one group (#4267)', () => {
  const all = RESULT_GROUPS.flatMap((g) => g.types)
  expect(new Set(all).size).toBe(all.length)
})

it('keeps only the groups that have something, in order', () => {
  expect(grouped(['news', 'bills', 'meetings', 'decisions'], (t) => t)).toEqual([
    { heading: 'Meetings and decisions', items: ['decisions', 'meetings'] },
    { heading: 'Laws', items: ['bills'] },
    { heading: 'News', items: ['news'] },
  ])
})

it('gives every kind of result a place in the All view (#5568)', () => {
  expect([...ALL_ORDER].sort()).toEqual(RESULT_GROUPS.flatMap((g) => g.types).sort())
  expect(inAllOrder(['news', 'jurisdictions', 'decisions', 'a new kind'], (t) => t)).toEqual(['decisions', 'jurisdictions', 'news', 'a new kind'])
})

it('leads with towns only when the words are a place’s whole name, its nickname or a ZIP (#5568)', () => {
  const place = { title: 'St. Testville', metadata: { nickname: 'T-Ville' } }
  for (const words of ['St. Testville', 'st testville', 't-ville']) expect(namesAPlace(place, words)).toBe(true)
  for (const words of ['testville', 'st testville budget', '']) expect(namesAPlace(place, words)).toBe(false)
  expect(namesAPlace({ title: 'Testville', metadata: { zip_code: '00001' } }, '00001')).toBe(true)
  expect(namesAPlace(undefined, 'testville')).toBe(false)
})

it('knows a place by its everyday name, however it is typed', () => {
  const merged = { title: 'Testville (Metro Testville and Sample County)', metadata: { type: 'city', state_code: 'TN', state: 'Tennessee' } }
  for (const words of ['Testville', 'testville tn', 'Testville, Tennessee']) expect(namesAPlace(merged, words)).toBe(true)
  expect(namesAPlace(merged, 'testville al')).toBe(false)
  expect(namesAPlace({ title: 'Testing-Fayette urban county', metadata: { type: 'city' } }, 'testing')).toBe(true)
  expect(namesAPlace({ title: 'Testing-Dade County', metadata: { type: 'county' } }, 'testing')).toBe(false)
  for (const [typed, listed] of [['O’Test', "O'Test"], ['canon city', 'Cañon City'], ['saint test', 'St. Test'], ['ft test', 'Fort Test']])
    expect(namesAPlace({ title: listed }, typed)).toBe(true)
})

it('knows a place typed without its space, or with one too many (#5766)', () => {
  const place = { title: 'Testing Brook', metadata: { type: 'city', state_code: 'AL', state: 'Alabama' } }
  for (const words of ['testingbrook', 'Testingbrook AL', 'testing brook']) expect(namesAPlace(place, words)).toBe(true)
  expect(namesAPlace({ title: 'Testfield' }, 'test field')).toBe(true)
  expect(namesAPlace(place, 'testingbro')).toBe(false)
  expect(namesAPlace({ title: 'New T' }, 'newt')).toBe(false)
})
