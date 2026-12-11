import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import ReadsLayerMenu from './ReadsLayerMenu'
import { layerOptions } from '../home/compareLayers'

describe('ReadsLayerMenu (#3195)', () => {
  it('labels the select "Compare:", shows the chosen layer and disables an option with no data, saying why', () => {
    const options = layerOptions(null, { place: 'Alabama', subject: 'data centers', survey: true }).map((o) => (o.layer === 'divergence' ? { ...o, disabled: true, label: 'Officials vs. public (none here)' } : o))
    const html = renderToStaticMarkup(<ReadsLayerMenu value="votes" options={options} onChange={() => {}} />)
    expect(html).toContain('Compare:')
    expect(html).toMatch(/<option value="votes" selected="">Official votes<\/option>/)
    expect(html).toMatch(/<option value="divergence" disabled="">Officials vs. public \(none here\)<\/option>/)
    expect(html).toContain('<option value="survey">Survey</option>')
  })
})
