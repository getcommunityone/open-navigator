import { expect, it } from 'vitest'
import { grouped, RESULT_GROUPS } from './resultGroups'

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
