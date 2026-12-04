import { describe, expect, it } from 'vitest'
import { pickCardCorner } from './countyCardCorner'

describe('pickCardCorner', () => {
  it('puts the card in the corner away from the county', () => {
    expect(pickCardCorner(0.2, 0.2)).toEqual({ h: 'right', v: 'bottom' })
    expect(pickCardCorner(0.8, 0.2)).toEqual({ h: 'left', v: 'bottom' })
    expect(pickCardCorner(0.2, 0.8)).toEqual({ h: 'right', v: 'top' })
    expect(pickCardCorner(0.8, 0.8)).toEqual({ h: 'left', v: 'top' })
  })
  it('defaults the middle to top-left', () => {
    expect(pickCardCorner(0.5, 0.5)).toEqual({ h: 'left', v: 'top' })
  })
})
