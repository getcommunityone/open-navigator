import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import FitDisplay from './FitDisplay'
import { BOX_COLORS } from '../home/storyColors'
import { chartSpec } from '../../utils/stanceGame'

// Test-only counts: nothing here is served by the app. "Against" is the largest group on purpose.
describe('the speakers bars draw stances in their own colours (#1674, #1770)', () => {
  it('paints Spoke against red and Spoke for teal even when against ranks first', () => {
    const spec = chartSpec('positions', { available: true, totals: { speakers_for: 6, speakers_against: 30, speakers_question: 4, speakers_neutral: 8 } } as never, null, undefined)
    expect(spec).not.toBeNull()
    const out = renderToStaticMarkup(<FitDisplay spec={spec as never} scopeLabel="National" units={null} />)
    const fillOf = (key: string) => new RegExp(`data-group="${key}"[\\s\\S]*?class="stance-fit-bar" style="[^"]*background:(#[0-9A-Fa-f]{6})`).exec(out)?.[1]
    expect(fillOf('Spoke against')?.toLowerCase()).toBe(BOX_COLORS.against.toLowerCase())
    expect(fillOf('Spoke for')?.toLowerCase()).toBe(BOX_COLORS.for.toLowerCase())
    expect(fillOf('Took no side')?.toLowerCase()).toBe(BOX_COLORS.neutral.toLowerCase())
  })
})
