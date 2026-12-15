import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { describe, expect, it } from 'vitest'

/**
 * #2413: `guardWhileOffMap` (clusterMap.tsx) replaces private leaflet.markercluster internals so that leaving the map
 * mid-load doesn't throw "getMinZoom of null". An upgrade that renames or drops one of them would silently bring the
 * error back, so this pins every internal the guard touches in the installed library's own source. If it fails, check
 * the guard against the new version before changing this test.
 */
const require = createRequire(import.meta.url)
const pkgPath = require.resolve('leaflet.markercluster/package.json')
const src = readFileSync(pkgPath.replace(/package\.json$/, 'dist/leaflet.markercluster-src.js'), 'utf8')
const version = JSON.parse(readFileSync(pkgPath, 'utf8')).version as string

describe('the markercluster internals guardWhileOffMap relies on (#2413)', () => {
  it('is the 1.5 line the guard was written against', () => {
    expect(version).toMatch(/^1\.5\./)
  })

  it('still has the group methods the guard wraps or replaces', () => {
    expect(src).toMatch(/_addLayer: function \(layer, zoom\)/)
    expect(src).toMatch(/_refreshClustersIcons: function \(\)/)
  })

  it('still builds _topClusterLevel and gives clusters _recursivelyAddChildrenToMap', () => {
    expect(src).toMatch(/this\._topClusterLevel = new this\._markerCluster\(/)
    expect(src).toMatch(/_recursivelyAddChildrenToMap: function \(startPos, zoomLevel, bounds\)/)
  })

  it('still reports chunked progress through options.chunkProgress', () => {
    expect(src).toMatch(/chunkProgress = this\.options\.chunkProgress/)
    expect(src).toMatch(/chunkProgress\(offset, l, /)
  })
})
