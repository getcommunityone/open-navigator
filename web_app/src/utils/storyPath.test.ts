import { describe, expect, it } from 'vitest'
import { canonicalStoryLocation, parseStoryPath, queryFormLocation, stateFromSlug, stateSlug, storyHref, storyStatePath } from './storyPath'

describe('story path URLs (#2216)', () => {
  it('slugs states from states.json and back', () => {
    expect(stateSlug('NY')).toBe('new-york')
    expect(stateSlug('dc')).toBe('district-of-columbia')
    expect(stateSlug('ZZ')).toBeNull()
    expect(stateFromSlug('new-york')).toBe('NY')
    expect(stateFromSlug('New-York')).toBe('NY')
    expect(stateFromSlug('atlantis')).toBeNull()
  })

  it('builds the path form, with state in the path and the rest in the query', () => {
    expect(storyStatePath('guns', 'AL')).toBe('/stories/guns/alabama')
    expect(storyStatePath('guns', null)).toBe('/stories/guns')
    expect(storyHref('guns', null, '?state=TN&city=Nashville&screen=overview')).toBe('/stories/guns/tennessee?city=Nashville&screen=overview')
    expect(storyHref('guns', 'GA', 'screen=said')).toBe('/stories/guns/georgia?screen=said')
    // No state: a city means nothing on its own, so it is dropped.
    expect(storyHref('guns', null, '?city=Nashville&screen=overview')).toBe('/stories/guns?screen=overview')
  })

  it('parses story paths in both forms', () => {
    expect(parseStoryPath('/stories/guns')).toEqual({ storyId: 'guns', stateSlug: null })
    expect(parseStoryPath('/stories/guns/new-york')).toEqual({ storyId: 'guns', stateSlug: 'new-york' })
    expect(parseStoryPath('/stories')).toBeNull()
    expect(parseStoryPath('/search')).toBeNull()
  })

  it('reads a path URL as the query form; an explicit ?state= wins', () => {
    const a = queryFormLocation('/stories/guns/alabama', '?screen=said')
    expect(a.pathname).toBe('/stories/guns')
    expect(a.search.get('state')).toBe('AL')
    expect(a.search.get('screen')).toBe('said')
    expect(queryFormLocation('/stories/guns/alabama', '?state=GA').search.get('state')).toBe('GA')
    expect(queryFormLocation('/search', '?state=GA').pathname).toBe('/search')
  })

  it('canonicalizes ?state= into the path, and leaves canonical addresses alone', () => {
    expect(canonicalStoryLocation('/stories/guns', '?state=AL&screen=overview')).toBe('/stories/guns/alabama?screen=overview')
    expect(canonicalStoryLocation('/stories/guns/alabama', '?state=GA&city=Macon')).toBe('/stories/guns/georgia?city=Macon')
    expect(canonicalStoryLocation('/stories/guns/atlantis', '?screen=said')).toBe('/stories/guns?screen=said')
    expect(canonicalStoryLocation('/stories/guns/alabama', '?screen=said')).toBeNull()
    expect(canonicalStoryLocation('/stories/guns', '')).toBeNull()
    expect(canonicalStoryLocation('/search', '?state=AL')).toBeNull()
  })
})
