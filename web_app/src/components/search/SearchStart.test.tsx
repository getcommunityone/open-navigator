// #4565: the search start promises only what each lookup answers.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import SearchStart from './SearchStart'

describe('SearchStart', () => {
  it('says Who governs answers whether the city, town or county decides, not who sits on a school board', () => {
    const out = renderToStaticMarkup(
      <MemoryRouter>
        <SearchStart onTry={() => undefined} />
      </MemoryRouter>,
    )
    expect(out).toContain('href="/who-governs"')
    expect(out).toContain('Whether your city, your town or your county makes the local decisions where you live.')
    expect(out).not.toMatch(/school board|who sits on/i)
  })
})
