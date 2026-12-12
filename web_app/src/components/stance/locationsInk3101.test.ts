import { describe, expect, it } from 'vitest'
import { BUILDING_INK, CLUSTER_FILL, CONSTRUCTION_INK, OPERATING_INK, SITE_INK } from './siteMarkers'
import { CAMERA_COLOR } from './cameraColor'
import { HEALTH_COLOR } from './healthColor'

// #3101 (owner, 2026-12-11): the locations layers draw dark grey, never the slate green or teal that read as a side.
describe('locations ink (#3101)', () => {
  it('is dark grey on the group circle, cameras and health centers', () => {
    expect(SITE_INK).toBe('#374151')
    expect(CLUSTER_FILL).toBe(SITE_INK)
    expect(CAMERA_COLOR).toBe(SITE_INK)
    expect(HEALTH_COLOR).toBe(SITE_INK)
  })
  it('stays apart from the site status colours and the old side-like greens', () => {
    for (const c of [BUILDING_INK, OPERATING_INK, CONSTRUCTION_INK, '#354F52', '#0f766e']) {
      expect(SITE_INK.toLowerCase()).not.toBe(c.toLowerCase())
    }
  })
})
