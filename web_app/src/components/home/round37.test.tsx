import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import MapMeetingKpis, { drilledKpis } from './MapMeetingKpis'
import StepUpScopeLine from './StepUpScopeLine'
import { withMeetingCount } from './HomeDataStories'
import type { ResolvedScope } from '../../utils/resolveStoryScope'

describe('round 37: every meeting count on one strip (#2712)', () => {
  const kpis = { stateName: 'Alabama', stateCount: 89, countyName: 'Tuscaloosa County', countyCount: 2 }
  it('the strip shows the state and county meeting counts and no public-side or officials-side number (#3079)', () => {
    const html = renderToStaticMarkup(<MapMeetingKpis subject="data centers" kpis={drilledKpis(kpis)} />)
    expect(html).toContain('data-kpi="first"')
    expect(html).toContain('data-kpi="second"')
    expect(html).not.toContain('data-kpi="sided"')
    expect(html).not.toMatch(/took a side|not read yet|public.s side|officials.? side/i)
    const col = renderToStaticMarkup(<MapMeetingKpis subject="data centers" kpis={drilledKpis(kpis)} variant="column" />)
    expect(col).not.toMatch(/took a side|not read yet|public.s side|officials.? side/i)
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
