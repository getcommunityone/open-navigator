import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import StepUpScopeLine from './StepUpScopeLine'
import { resolveStoryScope } from '../../utils/resolveStoryScope'

const tusc = (cityMeetings: number | null, stateMeetings = 40) =>
  resolveStoryScope({ topic: 'data centers', stateCode: 'AL', stateName: 'Alabama', city: 'Tuscaloosa', cityMeetings, county: 'unavailable', stateMeetings })

describe('the step-up scope label (#2469)', () => {
  it('names the asked place, its real count and the place shown, on one line', () => {
    const out = renderToStaticMarkup(<StepUpScopeLine resolved={tusc(2)} onBroaden={() => {}} />)
    expect(out).toContain('Tuscaloosa · 2 meetings, too few — showing Alabama')
    expect(out).toContain('data-shown-level="state"')
    expect(out).toContain('Show the whole country')
  })
  it('uses the singular and never invents a count', () => {
    expect(renderToStaticMarkup(<StepUpScopeLine resolved={tusc(1)} />)).toContain('1 meeting, too few')
    expect(renderToStaticMarkup(<StepUpScopeLine resolved={tusc(0)} />)).toContain('0 meetings, too few')
  })
  it('steps a thin state up to the country with no broaden control left', () => {
    const r = resolveStoryScope({ topic: 'data centers', stateCode: 'WY', stateName: 'Wyoming', city: null, stateMeetings: 3 })
    const out = renderToStaticMarkup(<StepUpScopeLine resolved={r} onBroaden={() => {}} />)
    expect(out).toContain('Wyoming · 3 meetings, too few — showing the whole country')
    expect(out).not.toContain('<button')
  })
  it('renders nothing when the story speaks for the place asked', () => {
    expect(renderToStaticMarkup(<StepUpScopeLine resolved={tusc(9)} />)).toBe('')
  })
})
