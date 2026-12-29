// @vitest-environment node
// What the reader built up on a page is there again after Back (#5496).
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { ENTRY_VALUES, keepEntryValue, keptEntryValue, useEntryState } from './useEntryState'

function Shown({ name }: { name: string }) {
  const [shown] = useEntryState(name, 10)
  return <output>{shown}</output>
}

const at = (key: string, name: string) =>
  renderToStaticMarkup(
    <MemoryRouter initialEntries={[{ pathname: '/', key }]}>
      <Shown name={name} />
    </MemoryRouter>,
  )

describe('a value kept for the history entry', () => {
  it('starts from the given value on an entry the reader has not been to', () => {
    expect(at('first-visit', 'feed-shown')).toBe('<output>10</output>')
  })

  it('is there again when the reader returns to the entry', () => {
    keepEntryValue('been-here feed-shown', 30)
    expect(at('been-here', 'feed-shown')).toBe('<output>30</output>')
  })

  it('belongs to that entry and that name only', () => {
    keepEntryValue('entry-a feed-shown', 40)
    expect(at('entry-b', 'feed-shown')).toBe('<output>10</output>')
    expect(at('entry-a', 'other-list')).toBe('<output>10</output>')
  })

  it('drops the oldest value past the limit', () => {
    keepEntryValue('oldest x', 1)
    for (let i = 0; i < ENTRY_VALUES; i++) keepEntryValue(`fill-${i} x`, i)
    expect(keptEntryValue('oldest x')).toBeUndefined()
    expect(keptEntryValue(`fill-${ENTRY_VALUES - 1} x`)).toBe(ENTRY_VALUES - 1)
  })
})
