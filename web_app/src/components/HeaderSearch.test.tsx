import { describe, expect, it } from 'vitest'
import { lookingForHref, LOOKING_FOR } from './HeaderSearch'

const params = (href: string) => Object.fromEntries(new URLSearchParams(href.split('?')[1]))

describe('lookingForHref', () => {
  it('offers the six kinds the owner named', () => {
    expect(LOOKING_FOR.map((o) => o.label)).toEqual(['Meetings', 'Decisions', 'Officials', 'Towns', 'Topics', 'Nonprofits'])
  })

  it('searches one kind, held to the header place', () => {
    expect(params(lookingForHref('decisions', ' zoning ', '?state=AL&city=Tuscaloosa'))).toEqual({
      state: 'AL', city: 'Tuscaloosa', q: 'zoning', types: 'decisions',
    })
  })

  it('looks for officials only, never private people', () => {
    expect(params(lookingForHref('officials', 'mayor', ''))).toEqual({ q: 'mayor', types: 'leaders' })
  })

  it('looks for towns everywhere, and for nonprofits as a kind of organization', () => {
    expect(params(lookingForHref('towns', 'Dothan', '?state=AL&city=Tuscaloosa'))).toEqual({ q: 'Dothan', types: 'jurisdictions' })
    expect(params(lookingForHref('nonprofits', '', ''))).toEqual({ types: 'organizations', org_type: 'nonprofit' })
  })
})
