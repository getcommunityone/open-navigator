// #5385: a second search from the top of home moves to the results again, though the address already says #search.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const src = readFileSync(new URL('./HomeHero.tsx', import.meta.url), 'utf8')

describe('a repeat search from the hero', () => {
  it('marks every jump, from the box and from a topic chip', () => {
    expect(src).toContain('navigate(searchPath(query, value), { state: { searchJump: Date.now() } })')
    expect(src).toContain('search(term)')
    expect(src).toContain('onClick={onChip(topic.title)}')
  })
})
