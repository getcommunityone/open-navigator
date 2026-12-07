import { describe, expect, it } from 'vitest'
import { layerNote, parseLayer, resolveLayer } from './mapLayer'

describe('one map layer at a time (#2233)', () => {
  it('opens on comment colours where the public took a side', () => {
    expect(resolveLayer({ requested: null, hasSides: true, hasSites: true })).toEqual({ layer: 'comments', fellBack: false })
  })

  it('falls back to data center locations, else cities, when no comment took a side', () => {
    expect(resolveLayer({ requested: null, hasSides: false, hasSites: true })).toEqual({ layer: 'sites', fellBack: true })
    expect(resolveLayer({ requested: null, hasSides: false, hasSites: false })).toEqual({ layer: 'cities', fellBack: true })
  })

  it('honours the reader’s choice where it can be drawn', () => {
    expect(resolveLayer({ requested: 'sites', hasSides: true, hasSites: true })).toEqual({ layer: 'sites', fellBack: false })
    expect(resolveLayer({ requested: 'comments', hasSides: false, hasSites: true })).toEqual({ layer: 'sites', fellBack: true })
    expect(resolveLayer({ requested: 'sites', hasSides: true, hasSites: false })).toEqual({ layer: 'comments', fellBack: false })
  })

  it('reads ?layer= from the URL', () => {
    expect(parseLayer(new URLSearchParams('layer=sites'))).toBe('sites')
    expect(parseLayer(new URLSearchParams('layer=comments'))).toBe('comments')
    expect(parseLayer(new URLSearchParams('layer=bogus'))).toBeNull()
    expect(parseLayer(new URLSearchParams(''))).toBeNull()
  })

  it('says in one line why the map fell back', () => {
    expect(layerNote({ layer: 'sites', fellBack: true })).toBe('No public comments took a side here yet, so the map shows data center locations.')
    expect(layerNote({ layer: 'cities', fellBack: true })).toBe('No public comments took a side here yet, so the map shows the cities and towns with meetings.')
    expect(layerNote({ layer: 'comments', fellBack: false })).toBeNull()
  })

  it('camera topics (#2229) fall back to and switch to camera locations', () => {
    expect(resolveLayer({ requested: null, hasSides: false, hasSites: false, hasCameras: true })).toEqual({ layer: 'cameras', fellBack: true })
    expect(resolveLayer({ requested: 'cameras', hasSides: true, hasSites: false, hasCameras: true })).toEqual({ layer: 'cameras', fellBack: false })
    expect(resolveLayer({ requested: 'cameras', hasSides: true, hasSites: true })).toEqual({ layer: 'comments', fellBack: false })
    expect(parseLayer(new URLSearchParams('layer=cameras'))).toBe('cameras')
    expect(layerNote({ layer: 'cameras', fellBack: true })).toBe('No public comments took a side here yet, so the map shows license plate reader cameras.')
  })
})
