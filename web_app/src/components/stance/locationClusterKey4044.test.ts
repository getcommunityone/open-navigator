import { describe, expect, it } from 'vitest'
import { CLUSTER_KEY, JOB_CLUSTER_KEY, SHELTER_CLUSTER_KEY, layerClusterKey, siteLayerKey, type MapSite } from './siteMarkers'

const site = (id: string, status: string): MapSite => ({ id, name: id, status, latitude: 1, longitude: 1, operator: null, sourceName: null, license: null })
const pair = (status: string) => [{ site: site('a', status), x: 0, y: 0 }, { site: site('b', status), x: 1, y: 0 }]
const close = pair('operating')

describe('#4044 the grouped-pins key names the layer it is on', () => {
  it('Job centers layer: one grouped entry, and it says job centers', () => {
    const key = siteLayerKey(pair('job_center'), 5, layerClusterKey({ jobLayer: true }))
    const grouped = key.filter((k) => k.key === 'site-cluster')
    expect(grouped).toEqual([JOB_CLUSTER_KEY])
    expect(key.some((k) => /data center/i.test(String(k.label)))).toBe(false)
  })

  it('Shelters layer: one grouped entry, and it says shelters', () => {
    const key = siteLayerKey(pair('shelter'), 5, layerClusterKey({ shelterLayer: true }))
    expect(key.filter((k) => k.key === 'site-cluster')).toEqual([SHELTER_CLUSTER_KEY])
    expect(key.some((k) => /data center/i.test(String(k.label)))).toBe(false)
  })

  it('Data centers layer: unchanged, the data center sites entry', () => {
    expect(layerClusterKey({})).toBe(CLUSTER_KEY)
    expect(siteLayerKey(close, 5, layerClusterKey({}))).toEqual(siteLayerKey(close, 5))
    expect(siteLayerKey(close, 5).filter((k) => k.key === 'site-cluster')).toEqual([CLUSTER_KEY])
  })

  it('no grouped entry when no pins are grouped, on any layer', () => {
    const far = [{ site: close[0]!.site, x: 0, y: 0 }, { site: close[1]!.site, x: 100, y: 0 }]
    for (const layer of [{ jobLayer: true }, { shelterLayer: true }, {}]) {
      expect(siteLayerKey(far, 5, layerClusterKey(layer)).some((k) => k.key === 'site-cluster')).toBe(false)
    }
  })
})
