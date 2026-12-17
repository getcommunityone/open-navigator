import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import StatRow, { statDrillKind } from './StatRow'
import { meetingsDrillTopic, recordDrillScope } from '../../utils/dataStory'
import { drillSummary } from './KpiDrill'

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

  it('with a meetings topic, the meetings count opens its meetings too', () => {
    const html = renderToStaticMarkup(<StatRow stats={stats} label="Counts" roll={false} scope={{ ...scope, city: null }} meetingsTopic="data-centers" />)
    expect(html.match(/<button/g) ?? []).toHaveLength(4)
    expect(html).toContain('meetings where a data center came up: show the records')
    expect(statDrillKind('meetings', 'data-centers')).toBe('meetings')
    expect(statDrillKind('meetings', null)).toBeNull()
    expect(statDrillKind('agendas', null)).toBe('agendas')
  })

  it('the meetings tile drills only where the list adds up to it (#1292)', () => {
    // Only when the API says the count is the one the list holds (meetings_listed), never under a city.
    expect(meetingsDrillTopic('data-centers', { meetings: 12, meetings_listed: true }, null)).toBe('data-centers')
    expect(meetingsDrillTopic('short-term-rentals', { meetings: 12, meetings_listed: true }, null)).toBe('short-term-rentals')
    expect(meetingsDrillTopic('data-centers', { meetings: 12, meetings_listed: false }, null)).toBeNull()
    expect(meetingsDrillTopic('data-centers', { meetings: 12 }, null)).toBeNull()
    expect(meetingsDrillTopic('data-centers', { meetings: 12, meetings_listed: true }, 'Testville')).toBeNull()
    expect(meetingsDrillTopic('data-centers', { meetings: null, meetings_listed: true }, null)).toBeNull()
    expect(meetingsDrillTopic('data-centers', undefined, null)).toBeNull()
  })

  it("the meetings list's heading counts meetings, not the AI's readings", () => {
    const page = { kind: 'readings' as const, total: 12, items: [], available: true }
    expect(drillSummary({ kind: 'meetings', topic: 'data-centers' }, page, 'Testland')).toBe('12 meetings · Testland · each link opens the whole meeting')
  })
})
