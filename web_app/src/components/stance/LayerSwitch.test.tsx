import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import LayerSwitch from './LayerSwitch'

const buttons = (html: string) => [...html.matchAll(/<button[^>]*>/g)].map((m) => m[0])

describe('LayerSwitch (#2407)', () => {
  it('shows Comments selected with no sides yet (counties shaded by meetings)', () => {
    const [comments, sites] = buttons(renderToStaticMarkup(<LayerSwitch layer="comments" onLayer={() => {}} />))
    expect(comments).toContain('aria-pressed="true"')
    expect(sites).toContain('aria-pressed="false"')
  })
  it('offers Shelter locations on the homelessness topic and selects it while the map draws them (#2675)', () => {
    const html = renderToStaticMarkup(<LayerSwitch layer="sites" onLayer={() => {}} locations="shelters" />)
    expect(html).toContain('Shelter locations')
    expect(html).not.toContain('Data center locations')
    const [comments, shelters] = buttons(html)
    expect(comments).toContain('aria-pressed="false"')
    expect(shelters).toContain('aria-pressed="true"')
  })
  it('never disables Comments', () => {
    const html = renderToStaticMarkup(<LayerSwitch layer="sites" onLayer={() => {}} />)
    expect(html).not.toContain('disabled')
  })
})
