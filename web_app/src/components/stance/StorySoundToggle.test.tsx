import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import ScopeBar from './ScopeBar'
import StorySoundToggle from './StorySoundToggle'

describe('StorySoundToggle (#5158)', () => {
  it('renders a role="switch" button labelled Story sound: Off by default', () => {
    const html = renderToStaticMarkup(<StorySoundToggle />)
    expect(html).toContain('role="switch"')
    expect(html).toContain('aria-checked="false"')
    expect(html).toContain('aria-label="Story sound: Off"')
    expect(html).toContain('data-testid="story-sound-toggle"')
  })

  it('renders inside ScopeBar [data-story-bar] when passed as extra', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <ScopeBar
          backTo="/"
          backLabel="Data stories"
          title="The Data Center Story"
          label="National"
          stateCode={undefined}
          stateName={null}
          city={null}
          current="Overview"
          heading={<h1>Data centers</h1>}
          extra={<StorySoundToggle />}
          placeOpen={false}
          onPlaceOpenChange={() => {}}
          onApply={() => {}}
        />
      </MemoryRouter>,
    )
    expect(html).toContain('data-story-bar=""')
    expect(html).toContain('data-testid="story-sound-toggle"')
    expect(html).toContain('aria-label="Story sound: Off"')
  })

  it('is wired into DataStory unconditionally (so signed-out readers see it)', () => {
    const src = readFileSync(new URL('../../pages/DataStory.tsx', import.meta.url), 'utf8')
    expect(src).toContain('extra={<StorySoundToggle />}')
  })
})
