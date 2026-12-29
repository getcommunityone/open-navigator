// @vitest-environment node
// What the reader built up on a page is there again after Back (#5496).
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { ENTRY_VALUES, entryValueId, keepEntryValue, keptEntryValue, useEntryState } from './useEntryState'

function Shown({ name, start = 10 }: { name: string; start?: number | string }) {
  const [shown] = useEntryState(name, start)
  return <output>{shown}</output>
}

const at = (key: string, name: string, start?: number | string, address = '/') =>
  renderToStaticMarkup(
    <MemoryRouter initialEntries={[{ pathname: address.split('?')[0], search: address.includes('?') ? `?${address.split('?')[1]}` : '', key }]}>
      <Shown name={name} start={start} />
    </MemoryRouter>,
  )

describe('a value kept for the history entry', () => {
  it('starts from the given value on an entry the reader has not been to', () => {
    expect(at('first-visit', 'feed-shown')).toBe('<output>10</output>')
  })

  it('is there again when the reader returns to the entry', () => {
    keepEntryValue(entryValueId('been-here', '/', 'feed-shown'), 30)
    expect(at('been-here', 'feed-shown')).toBe('<output>30</output>')
  })

  it('belongs to that entry, that page and that name only', () => {
    keepEntryValue(entryValueId('entry-a', '/', 'feed-shown'), 40)
    expect(at('entry-b', 'feed-shown')).toBe('<output>10</output>')
    expect(at('entry-a', 'other-list')).toBe('<output>10</output>')
    expect(at('entry-a', 'feed-shown', 10, '/reels')).toBe('<output>10</output>')
  })

  it('keeps whatever is on screen for the entry, with no click needed', () => {
    // The feed stays on screen when a search made from the page adds an entry: the count must be kept for it too.
    at('search-added', 'feed-shown', 30)
    expect(keptEntryValue(entryValueId('search-added', '/', 'feed-shown'))).toBe(30)
  })

  it('ignores a kept value of another kind', () => {
    keepEntryValue(entryValueId('odd', '/', 'feed-shown'), 'thirty')
    expect(at('odd', 'feed-shown')).toBe('<output>10</output>')
  })

  it('never keeps the query string: it can carry a sign-in token', () => {
    at('with-token', 'feed-shown', 10, '/?token=secret-value&q=my+search')
    const id = entryValueId('with-token', '/', 'feed-shown')
    expect(id).not.toContain('secret-value')
    expect(id).not.toContain('search')
    expect(keptEntryValue(id)).toBe(10)
  })

  it('drops the oldest value past the limit', () => {
    keepEntryValue('oldest / x', 1)
    for (let i = 0; i < ENTRY_VALUES; i++) keepEntryValue(`fill-${i} / x`, i)
    expect(keptEntryValue('oldest / x')).toBeNull()
    expect(keptEntryValue(`fill-${ENTRY_VALUES - 1} / x`)).toBe(ENTRY_VALUES - 1)
  })
})
