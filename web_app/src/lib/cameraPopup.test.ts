import { describe, expect, it } from 'vitest'
import { cameraPopupHtml } from './cameraPopup'

describe('camera popup (#2229)', () => {
  it('shows the tags, escaped, and links the OSM record', () => {
    const html = cameraPopupHtml({ id: 'node/31431226', brand: 'Flock Safety', operator: 'Amarillo <Police>' })
    expect(html).toContain('Flock Safety')
    expect(html).toContain('Amarillo &lt;Police&gt;')
    expect(html).toContain('https://www.openstreetmap.org/node/31431226')
  })

  it('says a missing tag is untagged and never links a malformed id', () => {
    const html = cameraPopupHtml({ id: 'javascript:alert(1)', brand: null, operator: null })
    expect(html).toContain('Brand not tagged')
    expect(html).toContain('Operator not tagged')
    expect(html).not.toContain('href')
  })
})

describe('camera card details (#2954)', () => {
  const pin = {
    id: 'node/9',
    brand: 'Flock Safety',
    operator: null,
    lat: 47.0057,
    lon: -120.58627,
    facing: [165],
    mount_type: 'street_lamp',
    place_name: 'Ellensburg',
    county_name: 'Kittitas County',
    state_code: 'WA',
    last_seen: '2026-12-09',
  }

  it('shows which way it faces, where it is, and Street View looking that way', () => {
    const html = cameraPopupHtml(pin)
    expect(html).toContain('Faces south')
    expect(html).toContain('165° from north, as mapped')
    expect(html).toContain('data-camera-facing="165"')
    expect(html).toContain('Ellensburg, Kittitas County, WA')
    expect(html).toContain('street lamp')
    expect(html).toContain('December 9, 2026')
    expect(html).toContain('viewpoint=47.005700,-120.586270&amp;heading=165'.replace('&amp;', '&'))
  })

  it('says an unmapped direction is unmapped and gives Street View with no heading', () => {
    const html = cameraPopupHtml({ ...pin, facing: null })
    expect(html).toContain('Direction not mapped')
    expect(html).not.toContain('Faces')
    expect(html).not.toContain('heading=')
  })

  it('a multi-way camera reads every way, and Street View looks the first', () => {
    const html = cameraPopupHtml({ ...pin, facing: [90, 270] })
    expect(html).toContain('Faces east and west')
    expect(html).toContain('heading=90')
  })
})
