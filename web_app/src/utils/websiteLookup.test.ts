import { describe, expect, it } from 'vitest'
import { placeLabel } from './websiteLookup'

describe('placeLabel (#2797)', () => {
  it('drops the id and keeps the name and state from a batch place line', () => {
    expect(placeLabel('naguabo_municipio_72103,Naguabo Municipio, PR')).toBe('Naguabo Municipio, PR')
  })
  it('keeps a town marker and names with commas after the id', () => {
    expect(placeLabel('delta_3901,Delta town/township, OH')).toBe('Delta town/township, OH')
  })
  it('returns the line unchanged when it has no id', () => {
    expect(placeLabel('Somewhere')).toBe('Somewhere')
  })
})
