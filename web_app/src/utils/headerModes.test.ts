import { describe, expect, it } from 'vitest'
import { headerModes, yourTownHref } from './headerPlace'

// #5205: which half of the header's Your Town | National switch is lit. Places here are test stand-ins.
const sp = (s: string) => new URLSearchParams(s)
const saved = { state: 'AL', city: 'Tuscaloosa' }
const tus = { stateCode: 'AL', city: 'Tuscaloosa' }

describe('headerModes', () => {
  it('a town page lights Your Town and names the page town, over a saved one or none', () => {
    const salem = { stateCode: 'MA', city: 'Salem' }
    expect(headerModes('/jurisdiction/123', sp(''), saved, salem)).toEqual({ active: 'place', town: salem })
    expect(headerModes('/this-week/123', sp(''), null, salem)).toEqual({ active: 'place', town: salem })
    expect(headerModes('/your-town', sp(''), null)).toEqual({ active: 'place', town: null })
  })

  it("a state's own page is part of National", () => {
    expect(headerModes('/jurisdiction/al', sp(''), saved, { stateCode: 'AL', city: null })).toEqual({ active: 'national', town: tus })
  })

  it('topics, stories and search follow the address: a city is Your Town, a state or nothing is National', () => {
    for (const path of ['/stories', '/stories/data-centers', '/search', '/browse-topics']) {
      expect(headerModes(path, sp('state=GA&city=Atlanta'), saved)).toEqual({ active: 'place', town: { stateCode: 'GA', city: 'Atlanta' } })
      expect(headerModes(path, sp('state=GA'), saved)).toEqual({ active: 'national', town: tus })
      expect(headerModes(path, sp(''), saved)).toEqual({ active: 'national', town: tus })
      expect(headerModes(path, sp(''), null)).toEqual({ active: 'national', town: null })
    }
  })

  it('home follows its scope: the saved town, National when chosen or drilled, National with nothing saved', () => {
    expect(headerModes('/', sp(''), saved)).toEqual({ active: 'place', town: tus })
    expect(headerModes('/', sp('scope=national'), saved)).toEqual({ active: 'national', town: tus })
    expect(headerModes('/', sp('map_state=GA'), saved)).toEqual({ active: 'national', town: tus })
    expect(headerModes('/', sp('state=GA'), saved)).toEqual({ active: 'national', town: tus })
    expect(headerModes('/', sp(''), null)).toEqual({ active: 'national', town: null })
  })

  it('a page with no place lights neither, and still names the saved town', () => {
    expect(headerModes('/chat', sp(''), saved)).toEqual({ active: null, town: tus })
  })

  it('never names a state alone, or a bad code, as a town; a saved county counts', () => {
    expect(headerModes('/chat', sp(''), { state: 'AL', city: null }).town).toBeNull()
    expect(headerModes('/chat', sp(''), { state: 'ZZ', city: 'Nowhere' }).town).toBeNull()
    expect(headerModes('/chat', sp(''), { state: 'AL', city: '', county: 'Bibb County' }).town).toEqual({ stateCode: 'AL', city: 'Bibb County' })
  })

  it('yourTownHref opens the named town, or the page that asks', () => {
    expect(yourTownHref(tus)).toBe('/your-town?state=AL&city=Tuscaloosa')
    expect(yourTownHref(null)).toBe('/your-town')
  })
})
