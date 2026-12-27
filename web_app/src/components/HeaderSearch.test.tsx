import { describe, expect, it } from 'vitest'
import { LOOKING_FOR } from './HeaderSearch'

describe('search by type', () => {
  it('offers the types in the order of the design, officials never as all persons', () => {
    expect(LOOKING_FOR.map((o) => o.label)).toEqual(['Officials', 'Meetings', 'Events', 'Decisions', 'Towns', 'Topics', 'Nonprofits'])
    expect(LOOKING_FOR.map((o) => o.params.types)).not.toContain('persons')
  })
})
