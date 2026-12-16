import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { GiveLineView, nonprofitIdentifier } from './GiveLine'

const ON = { enabled: true, communityone_slug: 'communityone', webhook_token: null }
const base = { action: 'add_public_hearing', topic: 'data-centers', stateCode: 'AL' }

describe('GiveLine (#2348, #2364)', () => {
  it('shows nothing until the owner turns giving on', () => {
    const nonprofit = { ein: '123456789', everyorgSlug: null, name: 'River Trust' }
    expect(renderToStaticMarkup(<GiveLineView config={undefined} {...base} nonprofit={nonprofit} />)).toBe('')
    expect(
      renderToStaticMarkup(<GiveLineView config={{ ...ON, enabled: false, communityone_slug: null }} {...base} nonprofit={nonprofit} />),
    ).toBe('')
  })

  it('gives to the nonprofit by its EIN when the record has one', () => {
    const html = renderToStaticMarkup(
      <GiveLineView config={ON} {...base} nonprofit={{ ein: '12-3456789', everyorgSlug: null, name: 'River Trust' }} />,
    )
    expect(html).toContain('give to River Trust')
    expect(html).toContain('href="https://www.every.org/123456789#donate"')
    expect(html).toContain('support CommunityOne')
  })

  it('prefers the Every.org slug over the EIN', () => {
    expect(nonprofitIdentifier({ ein: '123456789', everyorgSlug: 'river-trust', name: 'River Trust' })).toBe('river-trust')
  })

  it('hides the nonprofit link when the record has no verified EIN or slug', () => {
    for (const nonprofit of [
      null,
      { ein: null, everyorgSlug: null, name: 'River Trust' },
      { ein: '1234', everyorgSlug: null, name: 'River Trust' },
      { ein: '123456789', everyorgSlug: null, name: '  ' },
    ]) {
      const html = renderToStaticMarkup(<GiveLineView config={ON} {...base} nonprofit={nonprofit} />)
      expect(html).not.toContain('give to')
      expect(html).not.toContain('data-give="nonprofit"')
      expect(html).toContain('support CommunityOne')
    }
  })
})
