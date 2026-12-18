import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { GiveNonprofitLine, nonprofitIdentifier } from './GiveLine'

const ON = { enabled: true, communityone_slug: 'communityone', webhook_token: null }
const base = { action: 'add_public_hearing', topic: 'data-centers', stateCode: 'AL' }

describe('GiveNonprofitLine (#2348, #2364)', () => {
  it('shows nothing until the owner turns Every.org on', () => {
    const nonprofit = { ein: '123456789', everyorgSlug: null, name: 'River Trust' }
    expect(renderToStaticMarkup(<GiveNonprofitLine config={undefined} {...base} nonprofit={nonprofit} />)).toBe('')
    expect(
      renderToStaticMarkup(
        <GiveNonprofitLine config={{ ...ON, enabled: false, communityone_slug: null }} {...base} nonprofit={nonprofit} />,
      ),
    ).toBe('')
  })

  it('gives to the nonprofit by its EIN when the record has one', () => {
    const html = renderToStaticMarkup(
      <GiveNonprofitLine config={ON} {...base} nonprofit={{ ein: '12-3456789', everyorgSlug: null, name: 'River Trust' }} />,
    )
    expect(html).toContain('give to River Trust')
    expect(html).toContain('href="https://www.every.org/123456789#donate"')
  })

  it('prefers the Every.org slug over the EIN', () => {
    expect(nonprofitIdentifier({ ein: '123456789', everyorgSlug: 'river-trust', name: 'River Trust' })).toBe('river-trust')
  })

  it('shows nothing when the record has no verified EIN or slug', () => {
    for (const nonprofit of [
      null,
      { ein: null, everyorgSlug: null, name: 'River Trust' },
      { ein: '1234', everyorgSlug: null, name: 'River Trust' },
      { ein: '123456789', everyorgSlug: null, name: '  ' },
    ]) {
      expect(renderToStaticMarkup(<GiveNonprofitLine config={ON} {...base} nonprofit={nonprofit} />)).toBe('')
    }
  })
})
