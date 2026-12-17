import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import NothingFound from './NothingFound'

const noop = () => {}
const html = (p: Partial<Parameters<typeof NothingFound>[0]>) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <NothingFound q="bees" state="" city="" chips={[]} onWholeState={noop} onNationwide={noop} onClearAll={noop} {...p} />
    </MemoryRouter>,
  )

describe('Nothing found (#4267)', () => {
  it('in a town: offers the state, the country, and the town’s own page', () => {
    const out = html({ state: 'AL', city: 'Tuscaloosa' })
    expect(out).toContain('Nothing found for “bees” in Tuscaloosa, AL')
    expect(out).toContain('Search all of Alabama')
    expect(out).toContain('Search the whole country')
    expect(out).toContain('href="/your-town?state=AL&amp;city=Tuscaloosa"')
  })

  it('names each filter it can take off', () => {
    const out = html({ chips: [{ key: 'cause_id', label: 'Cause: Housing', remove: noop }] })
    expect(out).toContain('Remove Cause: Housing')
    expect(out).not.toContain('Clear all filters')
    expect(out).not.toContain('Search the whole country')
  })

  it('nationwide with no filter: still leads somewhere', () => {
    const out = html({})
    expect(out).not.toContain('<button')
    expect(out).toContain('href="/browse-topics"')
    expect(out).toContain('href="/chat"')
  })
})
