import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { HeroMapHostProvider, HeroMapSlot } from './heroMapHost'

describe('the home hero map host (#1458)', () => {
  it('draws a layout slot the live map node can move into', () => {
    const html = renderToStaticMarkup(
      <HeroMapHostProvider>
        <HeroMapSlot />
      </HeroMapHostProvider>,
    )
    expect(html).toContain('home-story-map')
  })
})
