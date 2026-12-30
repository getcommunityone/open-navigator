import { describe, expect, it } from 'vitest'
import { apiErrorText, placesFor, progressLabel, safePageUrl, yieldLabel, pastedPage } from './savePageQueue'

describe('progressLabel', () => {
  it('says done, skipped and to do out of the total', () => {
    expect(progressLabel({ done: 3, skipped: 1, todo: 12, total: 16 })).toBe('3 done · 1 skipped · 12 to do (of 16)')
  })
})

describe('safePageUrl', () => {
  it('keeps http(s) links and drops anything else', () => {
    expect(safePageUrl('https://boroughs.org/dir')).toBe('https://boroughs.org/dir')
    expect(safePageUrl('http://lkm.org/members')).toBe('http://lkm.org/members')
    expect(safePageUrl('javascript:alert(1)')).toBeNull()
    expect(safePageUrl('not a url')).toBeNull()
    expect(safePageUrl(null)).toBeNull()
  })
})

describe('yieldLabel', () => {
  it('reports the links found only once the page is saved', () => {
    expect(yieldLabel({ status: 'done', links_found: 42 })).toBe('Saved: 42 links found on the page.')
    expect(yieldLabel({ status: 'done', links_found: 1 })).toBe('Saved: 1 link found on the page.')
    expect(yieldLabel({ status: 'todo', links_found: null })).toBeNull()
  })

  it('keeps the places a save named through the refetch that carries none (#2767)', () => {
    const places = [{ jurisdiction_id: 'testville_zz', name: 'Testville', link_url: 'https://testville.example/' }]
    // After the save the view is refetched with a plain GET (matched_places null): the kept answer still shows.
    expect(placesFor({ task_id: 4 }, { taskId: 4, places }, null)).toEqual(places)
    expect(placesFor({ task_id: 5 }, { taskId: 4, places }, null)).toBeNull()
    expect(placesFor({ task_id: 4 }, null, places)).toEqual(places)
    expect(placesFor(null, { taskId: 4, places }, places)).toBeNull()
  })
})

describe('apiErrorText', () => {
  it('reads the app error message first, then FastAPI detail', () => {
    expect(apiErrorText({ response: { data: { message: 'this is the bot-check page' } } })).toBe('this is the bot-check page')
    expect(apiErrorText({ response: { data: { detail: 'No task 9' } } })).toBe('No task 9')
    expect(apiErrorText({ message: 'Network Error' })).toBe('Network Error')
  })
})

describe('pastedPage (#5754)', () => {
  const link = '<p><a href="https://town.example/agendas">Agendas</a></p>'
  it('keeps the links of a copied page', () => expect(pastedPage(link, 'Agendas')).toBe(link))
  it('keeps copied source as it is', () => expect(pastedPage('<pre>x</pre>' + link, '<!DOCTYPE html><html></html>')).toBe('<!DOCTYPE html><html></html>'))
  it('falls back to the words', () => expect(pastedPage('', 'Agendas')).toBe('Agendas'))
})
