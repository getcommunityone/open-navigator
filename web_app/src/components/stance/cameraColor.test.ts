import { describe, expect, it } from 'vitest'
import { CAMERA_COLOR } from './cameraColor'
import { CLUSTER_FILL, SITE_INK } from './siteMarkers'
import { CAMERA_KEY } from './CameraLayerFrame'

describe('camera layer colour (#2976)', () => {
  it('is the locations layers’ shared navy, the data center bubbles’ ink', () => {
    expect(CAMERA_COLOR).toBe(SITE_INK)
    expect(CAMERA_COLOR).toBe(CLUSTER_FILL)
  })

  it('the key draws every camera mark in that colour', () => {
    for (const item of CAMERA_KEY) expect(item.color).toBe(SITE_INK)
  })
})
