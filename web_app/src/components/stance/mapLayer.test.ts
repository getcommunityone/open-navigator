import { describe, expect, it } from 'vitest'
import { SHELTER_PRIVACY_NOTE, SHELTERS_SLUG, layerNote, locationTopicSlug, ownLayer, parseLayer, resolveLayer, topicPlaceCard, topicSites } from './mapLayer'

describe('one map layer at a time (#2233)', () => {
  it('opens on comment colours where the public took a side', () => {
    expect(resolveLayer({ requested: null, hasSides: true, hasSites: true })).toEqual({ layer: 'comments', fellBack: false })
  })

  it('stays on Comments with no sides: counties shaded by meetings, never dots or locations on its own (#2407, #2916)', () => {
    expect(resolveLayer({ requested: null, hasSides: false, hasSites: true })).toEqual({ layer: 'comments', fellBack: false })
    expect(resolveLayer({ requested: null, hasSides: false, hasSites: false })).toEqual({ layer: 'comments', fellBack: false })
  })

  it('honours the reader’s choice where it can be drawn', () => {
    expect(resolveLayer({ requested: 'sites', hasSides: true, hasSites: true })).toEqual({ layer: 'sites', fellBack: false })
    expect(resolveLayer({ requested: 'comments', hasSides: false, hasSites: true })).toEqual({ layer: 'comments', fellBack: false })
    // #2393: no longer silent; the map says the locations are missing.
    expect(resolveLayer({ requested: 'sites', hasSides: true, hasSites: false })).toEqual({ layer: 'comments', fellBack: false, missing: 'sites' })
  })

  it('reads ?layer= from the URL', () => {
    expect(parseLayer(new URLSearchParams('layer=sites'))).toBe('sites')
    expect(parseLayer(new URLSearchParams('layer=comments'))).toBe('comments')
    expect(parseLayer(new URLSearchParams('layer=bogus'))).toBeNull()
    expect(parseLayer(new URLSearchParams(''))).toBeNull()
  })

  it('says in one line why the map fell back', () => {
    expect(layerNote({ layer: 'sites', fellBack: true })).toBe('No public comments took a side here yet, so the map shows data center locations.')
    expect(layerNote({ layer: 'comments', fellBack: true })).toBeNull()
    expect(layerNote({ layer: 'comments', fellBack: false })).toBeNull()
  })

  it('camera topics (#2229) switch to camera locations, and stay on Comments unless the reader picks them (#2407)', () => {
    expect(resolveLayer({ requested: null, hasSides: false, hasSites: false, hasCameras: true })).toEqual({ layer: 'comments', fellBack: false })
    expect(resolveLayer({ requested: 'cameras', hasSides: true, hasSites: false, hasCameras: true })).toEqual({ layer: 'cameras', fellBack: false })
    expect(resolveLayer({ requested: 'cameras', hasSides: true, hasSites: true })).toEqual({ layer: 'comments', fellBack: false })
    expect(parseLayer(new URLSearchParams('layer=cameras'))).toBe('cameras')
    expect(layerNote({ layer: 'cameras', fellBack: true })).toBe('No public comments took a side here yet, so the map shows license plate reader cameras.')
  })
})

describe('a drilled state keeps the locations layer (#2393)', () => {
  it('waits while the locations load instead of showing comments', () => {
    expect(resolveLayer({ requested: 'sites', hasSides: true, hasSites: false, sitesPending: true })).toEqual({ layer: 'sites', fellBack: false, pending: true })
  })
  it('says so when none can be drawn, and shows comments only then', () => {
    const c = resolveLayer({ requested: 'sites', hasSides: true, hasSites: false, sitesPending: false })
    expect(c).toEqual({ layer: 'comments', fellBack: false, missing: 'sites' })
    expect(layerNote(c, 'Washington')).toBe('No data center locations are mapped in Washington yet, so the map shows meetings by county.')
  })
  it('shades counties by meetings when no comment took a side either', () => {
    const c = resolveLayer({ requested: 'sites', hasSides: false, hasSites: false })
    expect(c.layer).toBe('comments')
    expect(layerNote(c, 'Idaho')).toBe('No data center locations are mapped in Idaho yet, so the map shows meetings by county.')
  })
  it('draws the locations once they are there', () => {
    expect(resolveLayer({ requested: 'sites', hasSides: true, hasSites: true, sitesPending: false })).toEqual({ layer: 'sites', fellBack: false })
  })
})


describe('ownLayer: a topic keeps only its own locations layer (#2405)', () => {
  it('drops ?layer=sites on a topic without data center locations', () => {
    expect(ownLayer('sites', null)).toBeNull()
    const c = resolveLayer({ requested: ownLayer('sites', null), hasSides: false, hasSites: false })
    expect(c.layer).toBe('comments')
    expect(c.missing).toBeUndefined()
    expect(layerNote(c, 'Washington') ?? '').not.toMatch(/data center/i)
  })
  it('drops ?layer=cameras on data centers, and ?layer=sites on cameras', () => {
    expect(ownLayer('cameras', 'sites')).toBeNull()
    expect(ownLayer('sites', 'cameras')).toBeNull()
  })
  it('keeps the topic own locations layer and the plain layers', () => {
    expect(ownLayer('sites', 'sites')).toBe('sites')
    expect(ownLayer('cameras', 'cameras')).toBe('cameras')
    expect(ownLayer('comments', null)).toBe('comments')
    // #2916: an old ?layer=cities link is Comments now; there is no cities layer.
    expect(parseLayer(new URLSearchParams('layer=cities'))).toBe('comments')
  })
  it('still reports missing data center locations on the data-centers topic (#2393)', () => {
    expect(resolveLayer({ requested: ownLayer('sites', 'sites'), hasSides: true, hasSites: false }).missing).toBe('sites')
  })
})

describe('a drill keeps the Comments layer (#2407)', () => {
  it('a state with no sides keeps Comments, its counties shaded by meetings (no dots, no note)', () => {
    const c = resolveLayer({ requested: 'comments', hasSides: false, hasSites: true })
    expect(c).toEqual({ layer: 'comments', fellBack: false })
    expect(layerNote(c)).toBeNull()
  })
  it('a picked locations layer still carries into the state (#2393)', () => {
    expect(resolveLayer({ requested: 'sites', hasSides: false, hasSites: true })).toEqual({ layer: 'sites', fellBack: false })
    expect(resolveLayer({ requested: 'cameras', hasSides: false, hasSites: false, hasCameras: true })).toEqual({ layer: 'cameras', fellBack: false })
  })
})

describe('the shelter locations layer (#2675)', () => {
  it('reads ?layer=shelters', () => {
    expect(parseLayer(new URLSearchParams('layer=shelters'))).toBe('shelters')
  })
  it('is the homelessness topic’s own layer and ignored elsewhere (#2405)', () => {
    expect(ownLayer('shelters', 'shelters')).toBe('shelters')
    expect(ownLayer('shelters', 'sites')).toBeNull()
    expect(ownLayer('shelters', 'cameras')).toBeNull()
    expect(ownLayer('shelters', null)).toBeNull()
    // The data center layer is not the shelter topic's.
    expect(ownLayer('sites', 'shelters')).toBeNull()
  })
  it('draws as the locations layer when shelters are mapped, and says so when none are', () => {
    expect(resolveLayer({ requested: 'shelters', hasSides: true, hasSites: true })).toEqual({ layer: 'sites', fellBack: false })
    const none = resolveLayer({ requested: 'shelters', hasSides: true, hasSites: false })
    expect(none).toEqual({ layer: 'comments', fellBack: false, missing: 'sites' })
    expect(layerNote(none, 'Idaho', null, 'shelters')).toBe('No shelter locations are mapped in Idaho yet, so the map shows meetings by county.')
    expect(resolveLayer({ requested: 'shelters', hasSides: true, hasSites: false, sitesPending: true })).toEqual({ layer: 'sites', fellBack: false, pending: true })
  })
  it('keeps shelter points on the homelessness topic only', () => {
    expect(topicSites(SHELTERS_SLUG, [1])).toEqual([1])
    expect(topicSites('housing', [1])).toBeNull()
  })
  it('says domestic violence shelters are left out', () => {
    expect(SHELTER_PRIVACY_NOTE).toBe('Domestic violence shelters are left out to keep their locations private.')
  })
})

describe('a place card belongs to the topic on screen (#3979)', () => {
  const shelter = { status: 'shelter' as const }
  const job = { status: 'job_center' as const }
  const site = { status: 'operating' as const }

  it('keeps a shelter on Homelessness and shelters', () => {
    expect(topicPlaceCard(SHELTERS_SLUG, [shelter])).toEqual([shelter])
    expect(locationTopicSlug({ shelterLayer: true })).toBe(SHELTERS_SLUG)
  })

  it('drops a shelter when the topic is Entertainment, including a card left open from the previous topic', () => {
    expect(topicPlaceCard('entertainment', [shelter])).toBeNull()
    expect(topicPlaceCard('entertainment', null)).toBeNull()
    expect(topicPlaceCard('entertainment', [])).toBeNull()
    expect(locationTopicSlug({})).toBeNull()
  })

  it('does not show a job center or a data center site on Entertainment', () => {
    expect(topicPlaceCard('entertainment', [job])).toBeNull()
    expect(topicPlaceCard('entertainment', [site])).toBeNull()
    expect(topicPlaceCard('jobs-and-workforce', [job])).toEqual([job])
    expect(topicPlaceCard('data-centers', [site])).toEqual([site])
    expect(topicPlaceCard('data-centers', [shelter])).toBeNull()
  })
})
