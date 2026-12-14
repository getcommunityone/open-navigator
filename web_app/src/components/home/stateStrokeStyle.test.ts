import { describe, expect, it } from 'vitest'
import { stateStrokeStyle } from './HomeShapeMap'

// #3491: a drilled state's neighbours fade their fill, not their border.
describe('stateStrokeStyle (#3491)', () => {
  it('a neighbour of the drilled state keeps a visible border while its fill fades', () => {
    const s = stateStrokeStyle('MT', 'ID', true, 0.16)
    expect(s.opacity).toBe(1)
    expect(s.fillOpacity).toBe(0.16)
    expect(s.strokeOpacity).toBeGreaterThanOrEqual(0.8)
  })
  it('the drilled state hides under its counties once they are drawn', () => {
    expect(stateStrokeStyle('MT', 'MT', true, 0).opacity).toBe(0)
    expect(stateStrokeStyle('MT', 'MT', false, 1).opacity).toBe(1)
  })
  it('the national map keeps its hover dimming on the whole shape', () => {
    const s = stateStrokeStyle('MT', null, false, 0.62)
    expect(s.opacity).toBe(0.62)
    expect(s.fillOpacity).toBeUndefined()
  })
})
