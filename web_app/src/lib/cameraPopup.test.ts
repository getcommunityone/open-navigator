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
