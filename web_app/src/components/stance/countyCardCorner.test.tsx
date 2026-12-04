import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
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

describe('overlay wrapper contract', () => {
  it('the CSS keys on the corner attributes', () => {
    const c = pickCardCorner(0.1, 0.1)
    const html = renderToStaticMarkup(<div className="map-hover-wrap map-hover-wrap--overlay" data-h={c.h} data-v={c.v} />)
    expect(html).toContain('map-hover-wrap--overlay')
    expect(html).toContain('data-h="right"')
    expect(html).toContain('data-v="bottom"')
  })
})
