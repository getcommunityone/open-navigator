import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import StatRow from './StatRow'
import { recordDrillScope } from '../../utils/dataStory'

// Test-only counts: nothing here is served by the app.
const stats = [
  { key: 'meetings', value: 12, label: 'meetings where a data center came up' },
  { key: 'passages', value: 40, label: 'meeting passages quoted' },
  { key: 'agendas', value: 3, label: 'meeting agendas that name a data center' },
  { key: 'sites', value: 5, label: 'data center sites on record, from Epoch AI' },
]
const scope = { stateCode: 'ZZ', stateName: 'Testland', city: 'Testville' }

describe('StatRow drill-downs (#1292)', () => {
  it('makes record and passage counts buttons and leaves meetings plain while their read-meeting list is missing', () => {
    const html = renderToStaticMarkup(<StatRow stats={stats} label="Counts" roll={false} scope={scope} />)
    const buttons = html.match(/<button/g) ?? []
    expect(buttons).toHaveLength(3)
    expect(html).toContain('meeting agendas that name a data center: show the records')
    expect(html).toContain('meeting passages quoted: show the records')
    expect(html).not.toContain('meetings where a data center came up: show the records')
  })

  it('without a scope, no count is a button', () => {
    const html = renderToStaticMarkup(<StatRow stats={stats} label="Counts" roll={false} />)
    expect(html).not.toContain('<button')
  })

  it('lists sites for the state under a city, and says so in the label', () => {
    expect(recordDrillScope('sites', scope)).toEqual({ drill: { stateCode: 'ZZ', city: null }, label: 'Testland' })
    expect(recordDrillScope('passages', scope)).toEqual({ drill: { stateCode: 'ZZ', city: 'Testville' }, label: 'Testville, Testland' })
    expect(recordDrillScope('agendas', scope)).toEqual({ drill: { stateCode: 'ZZ', city: 'Testville' }, label: 'Testville, Testland' })
  })
})
