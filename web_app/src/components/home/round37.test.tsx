import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import MapMeetingKpis, { drilledKpis } from './MapMeetingKpis'
import StepUpScopeLine from './StepUpScopeLine'
import { sidedKpiLabel } from './HomeShapeMap'
import { withMeetingCount } from './HomeDataStories'
import type { ResolvedScope } from '../../utils/resolveStoryScope'

describe('round 37: every meeting count on one strip (#2712)', () => {
  const kpis = { stateName: 'Alabama', stateCount: 89, countyName: 'Tuscaloosa County', countyCount: 2 }
  it('the strip shows the took-a-side count as its third number', () => {
    const html = renderToStaticMarkup(<MapMeetingKpis subject="data centers" kpis={drilledKpis({ ...kpis, sided: { value: '4', label: 'where the public took a side · Alabama' } })} />)
    expect(html).toContain('data-kpi="sided"')
    expect(html).toContain('where the public took a side · Alabama')
    expect(html.indexOf('data-kpi="second"')).toBeLessThan(html.indexOf('data-kpi="sided"'))
  })
  it('no took-a-side number without the card reading', () => {
    expect(renderToStaticMarkup(<MapMeetingKpis subject="data centers" kpis={drilledKpis(kpis)} />)).not.toContain('data-kpi="sided"')
  })
  it('the label drops the leading "meetings" and names the place', () => {
    expect(sidedKpiLabel('meetings where the public took a side', 'Alabama')).toBe('where the public took a side · Alabama')
    expect(sidedKpiLabel('no side on record', 'Alabama')).toBe('no side on record · Alabama')
  })
  it('the step-up line leaves its count to the strip when told', () => {
    const resolved = { reason: 'x', askedName: 'Tuscaloosa', askedMeetings: 2, level: 'state', stateName: 'Alabama' } as unknown as ResolvedScope
    expect(renderToStaticMarkup(<StepUpScopeLine resolved={resolved} />)).toContain('2 meetings, too few')
    const onStrip = renderToStaticMarkup(<StepUpScopeLine resolved={resolved} countOnStrip />)
    expect(onStrip).toContain('too few meetings')
    expect(onStrip).not.toContain('2 meetings')
  })
  it('the phone context sentence takes the real national count, else stays as written', () => {
    const s = "At local meetings across the country, the public and officials don't always land on the same side of data centers."
    expect(withMeetingCount(s, 2493)).toBe("At 2,493 local meetings across the country, the public and officials don't always land on the same side of data centers.")
    expect(withMeetingCount(s, 0)).toBe(s)
    expect(withMeetingCount('Alabama had 89 meetings on data centers.', 2493)).toBe('Alabama had 89 meetings on data centers.')
    expect(withMeetingCount(null, 10)).toBeNull()
  })
})
